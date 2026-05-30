"""
后台检测服务：管理 Tracker 的启停、共享状态、帧数据缓存
"""
import os
import sys
import threading
import time
import json
import cv2
import numpy as np


class NumpyEncoder(json.JSONEncoder):
    """处理 numpy 类型的 JSON 编码器"""
    def default(self, obj):
        if isinstance(obj, (np.bool_,)):
            return bool(obj)
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)

# 确保项目路径可导入
_PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
_APP_MAIN_DIR = os.path.join(_PROJECT_DIR, 'application', 'main')
if _APP_MAIN_DIR not in sys.path:
    sys.path.insert(0, _APP_MAIN_DIR)

from infrastructure.handlers.track import Tracker
from infrastructure.detectors.intrusion_detector import parse_roi_string
from infrastructure.helper.resource_constraint_helper import ResourceConstraint


class DetectionService:
    """单例式检测服务，管理一次检测任务的全生命周期"""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop_event = threading.Event()

        # 任务状态
        self.status = 'idle'  # idle / running / completed / error
        self.error_msg = ''

        # 视频源信息
        self.video_path = ''
        self.video_name = ''
        self.save_vid = False
        self.output_video_path = ''

        # 最新帧缓存 (JPEG bytes)
        self._latest_frame = None
        self._latest_frame_lock = threading.Lock()

        # 最新事件数据
        self._latest_events = {}
        self._latest_events_lock = threading.Lock()

        # SSE 事件订阅者列表
        self._sse_clients = []
        self._sse_clients_lock = threading.Lock()

        # 累计统计
        self.stats = {
            'total_frames': 0,
            'total_parked': 0,
            'total_slow': 0,
            'total_wrong_way': 0,
            'total_intrusion': 0,
            'congestion_frames': 0,
            'total_events': 0,
            'fps': 0,
            'avg_latency_ms': 0,
            'cpu_percent': 0,
            'mem_mb': 0,
            'track_count': 0,
        }

        # 帧级历史 (用于图表，保留最近 200 帧)
        self._fps_history = []
        self._cpu_history = []
        self._track_history = []
        self._event_history = []  # 每帧事件数

        # 检测报告
        self.report = None

    @property
    def is_running(self):
        return self.status == 'running'

    def start_detection(self, video_path, **kwargs):
        """启动检测任务（后台线程）"""
        with self._lock:
            if self.status == 'running':
                return False, '检测任务正在运行中'

            self._reset_state()
            self.video_path = video_path
            self.video_name = os.path.basename(video_path)
            self.save_vid = kwargs.pop('save_video', False)
            self.output_video_path = ''
            self.status = 'running'
            self._stop_event.clear()

            self._thread = threading.Thread(
                target=self._run_detection,
                args=(video_path,),
                kwargs=kwargs,
                daemon=True,
            )
            self._thread.start()
            return True, '检测任务已启动'

    def stop_detection(self):
        """停止当前检测任务"""
        with self._lock:
            if self.status != 'running':
                return False, '没有正在运行的检测任务'
            self._stop_event.set()
            self.status = 'stopping'
            return True, '正在停止检测任务...'

    def get_latest_frame(self):
        """获取最新的 JPEG 帧（用于 MJPEG 流）"""
        with self._latest_frame_lock:
            return self._latest_frame

    def get_latest_events(self):
        """获取最新的事件数据"""
        with self._latest_events_lock:
            return self._latest_events.copy()

    def add_sse_client(self, client_queue):
        """添加 SSE 客户端队列"""
        with self._sse_clients_lock:
            self._sse_clients.append(client_queue)

    def remove_sse_client(self, client_queue):
        """移除 SSE 客户端队列"""
        with self._sse_clients_lock:
            if client_queue in self._sse_clients:
                self._sse_clients.remove(client_queue)

    def _reset_state(self):
        self._latest_frame = None
        self._latest_events = {}
        self._sse_clients = []
        self.stats = {
            'total_frames': 0,
            'total_parked': 0,
            'total_slow': 0,
            'total_wrong_way': 0,
            'total_intrusion': 0,
            'congestion_frames': 0,
            'total_events': 0,
            'fps': 0,
            'avg_latency_ms': 0,
            'cpu_percent': 0,
            'mem_mb': 0,
            'track_count': 0,
        }
        self._fps_history = []
        self._cpu_history = []
        self._track_history = []
        self._event_history = []
        self.error_msg = ''
        self.output_video_path = ''
        self.report = None
        # 状态转换计数：记录上一帧各事件状态的 track_id 集合
        self._prev_parked_ids = set()
        self._prev_slow_ids = set()
        self._prev_wrong_way_ids = set()
        self._prev_intruding_ids = set()
        self._prev_congested = False

    def _frame_callback(self, frame, frame_data):
        """Tracker 每帧回调：缓存帧数据、推送 SSE"""
        # 编码为 JPEG
        _, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        jpeg_bytes = jpeg.tobytes()

        with self._latest_frame_lock:
            self._latest_frame = jpeg_bytes

        with self._latest_events_lock:
            self._latest_events = frame_data

        # 更新统计
        self.stats['total_frames'] = int(frame_data['frame_idx']) + 1
        self.stats['fps'] = round(1000 / frame_data['latency_ms'], 1) if frame_data['latency_ms'] > 0 else 0
        self.stats['avg_latency_ms'] = float(frame_data['latency_ms'])
        self.stats['cpu_percent'] = float(frame_data['cpu_percent'])
        self.stats['mem_mb'] = float(frame_data['mem_mb'])
        self.stats['track_count'] = int(frame_data['track_count'])

        # 累计事件统计（状态转换计数：仅 False→True 计为新事件）
        tracks = frame_data.get('tracks', [])
        cur_parked_ids = set(t['track_id'] for t in tracks if t.get('events', {}).get('is_parked'))
        cur_slow_ids = set(t['track_id'] for t in tracks if t.get('events', {}).get('is_slow'))
        cur_wrong_way_ids = set(t['track_id'] for t in tracks if t.get('events', {}).get('is_wrong_way'))
        cur_intruding_ids = set(t['track_id'] for t in tracks if t.get('events', {}).get('is_intruding'))
        is_congested = frame_data.get('congestion', {}).get('is_congested', False)

        self.stats['total_parked'] += len(cur_parked_ids - self._prev_parked_ids)
        self.stats['total_slow'] += len(cur_slow_ids - self._prev_slow_ids)
        self.stats['total_wrong_way'] += len(cur_wrong_way_ids - self._prev_wrong_way_ids)
        self.stats['total_intrusion'] += len(cur_intruding_ids - self._prev_intruding_ids)
        if is_congested and not self._prev_congested:
            self.stats['congestion_frames'] += 1
        self.stats['total_events'] = (self.stats['total_parked'] + self.stats['total_slow']
                                      + self.stats['total_wrong_way'] + self.stats['total_intrusion']
                                      + self.stats['congestion_frames'])

        self._prev_parked_ids = cur_parked_ids
        self._prev_slow_ids = cur_slow_ids
        self._prev_wrong_way_ids = cur_wrong_way_ids
        self._prev_intruding_ids = cur_intruding_ids
        self._prev_congested = is_congested

        # 历史数据（最近200帧）
        self._fps_history.append(self.stats['fps'])
        self._cpu_history.append(frame_data['cpu_percent'])
        self._track_history.append(frame_data['track_count'])
        event_count = sum(1 for t in frame_data.get('tracks', []) if any(t.get('events', {}).values()))
        self._event_history.append(event_count)
        for h in [self._fps_history, self._cpu_history, self._track_history, self._event_history]:
            if len(h) > 200:
                h.pop(0)

        # 推送 SSE
        sse_data = json.dumps(frame_data, ensure_ascii=False, cls=NumpyEncoder)
        dead_clients = []
        with self._sse_clients_lock:
            for q in self._sse_clients:
                try:
                    q.put_nowait(sse_data)
                except Exception:
                    dead_clients.append(q)
            for q in dead_clients:
                self._sse_clients.remove(q)

    def _build_resource_constraint(self, kwargs):
        """从请求参数构建 ResourceConstraint"""
        device_preset = kwargs.get('device_preset')
        max_threads = kwargs.get('max_threads')
        memory_limit = kwargs.get('memory_limit_mb')
        target_fps = kwargs.get('target_fps')
        cpu_affinity = None
        if kwargs.get('cpu_affinity'):
            cpu_affinity = [int(x.strip()) for x in kwargs['cpu_affinity'].split(',')]

        if not any([device_preset, max_threads, memory_limit, cpu_affinity, target_fps]):
            return None

        rc = ResourceConstraint(
            device_preset=device_preset,
            max_threads=max_threads,
            memory_limit_mb=memory_limit,
            cpu_affinity=cpu_affinity,
            target_fps=target_fps,
        )
        return rc if rc.is_active else None

    def _run_detection(self, video_path, **kwargs):
        """后台线程中运行 Tracker"""
        was_stopped = False
        try:
            project_dir = _PROJECT_DIR
            # 根据模型类型选择权重文件
            model_type = kwargs.get('model_type', 'auto')
            if not kwargs.get('yolo_weights'):
                models_dir = os.path.join(project_dir, 'models')
                if model_type not in ('auto', 'yolov5', 'yolov8'):
                    # 具体模型名（如 yolov5s, yolov8n）：直接拼接路径
                    weights_path = os.path.join(models_dir, f'{model_type}.pt')
                    if os.path.isfile(weights_path):
                        kwargs['yolo_weights'] = weights_path
                if not kwargs.get('yolo_weights'):
                    if model_type == 'yolov8':
                        default_weights = os.path.join(models_dir, 'yolov8n.pt')
                    else:
                        default_weights = os.path.join(models_dir, 'yolov5s.pt')
                    kwargs['yolo_weights'] = default_weights
            yolo_weights = kwargs['yolo_weights']
            deep_sort_weights = kwargs.get('deep_sort_weights') or os.path.join(project_dir, 'models', 'ckpt.t7')
            deep_sort_config = os.path.join(project_dir, 'settings', 'deep_sort.yaml')
            output = kwargs.get('output') or os.path.join(project_dir, 'application', 'main', 'inference', 'output')

            import torch

            tracker = Tracker(
                source=video_path,
                yolo_weights=yolo_weights,
                deep_sort_config=deep_sort_config,
                deep_sort_weights=deep_sort_weights,
                output=output,
                conf_thres=kwargs.get('conf_thres', 0.35),
                iou_thres=kwargs.get('iou_thres', 0.5),
                classes=[1, 2, 3, 5, 7],
                imgsz=640,
                device='',
                show_vid=False,
                save_vid=self.save_vid,
                parking_min_displacement=kwargs.get('parking_min_displacement', 5.0),
                parking_consecutive_frames=kwargs.get('parking_consecutive_frames', 30),
                speed_threshold=kwargs.get('speed_threshold', 3.0),
                congestion_count=kwargs.get('congestion_count', 3),
                congestion_history=kwargs.get('congestion_history', 10),
                wrong_way_direction=kwargs.get('wrong_way_direction'),
                wrong_way_frames=kwargs.get('wrong_way_frames', 5),
                wrong_way_displacement=kwargs.get('wrong_way_displacement', 2.0),
                roi_points=parse_roi_string(kwargs['roi']) if kwargs.get('roi') else None,
                upper_ratio=kwargs.get('upper_ratio', 0.4),
                lower_ratio=kwargs.get('lower_ratio', 0.9231),
                model_type=kwargs.get('model_type', 'auto'),
                frame_skip=kwargs.get('frame_skip', 0),
                frame_callback=self._frame_callback,
                resource_constraint=self._build_resource_constraint(kwargs),
                stop_event=self._stop_event,
            )

            with torch.no_grad():
                report = tracker.detect()

            # 判断是否被用户主动停止
            was_stopped = self._stop_event.is_set()

            # 存储检测报告（仅正常完成时）
            if not was_stopped and report:
                self.report = report

            # 记录输出视频路径
            if self.save_vid:
                output_video = os.path.join(output, os.path.basename(video_path))
                if os.path.isfile(output_video):
                    self.output_video_path = output_video

            self.status = 'stopped' if was_stopped else 'completed'
        except StopIteration:
            was_stopped = self._stop_event.is_set()
            self.status = 'stopped' if was_stopped else 'completed'
        except Exception as e:
            self.status = 'error'
            self.error_msg = str(e)
            import traceback
            traceback.print_exc()
        finally:
            # 通知 SSE 客户端任务结束
            end_info = {
                'type': 'detection_end',
                'status': self.status,
                'output_video_available': bool(self.output_video_path),
                'report_available': bool(self.report),
            }
            with self._sse_clients_lock:
                for q in self._sse_clients:
                    try:
                        q.put_nowait(json.dumps(end_info))
                    except Exception:
                        pass

    def get_chart_data(self):
        """获取图表数据"""
        return {
            'fps_history': self._fps_history[-100:],
            'cpu_history': self._cpu_history[-100:],
            'track_history': self._track_history[-100:],
            'event_history': self._event_history[-100:],
        }

    def get_report_text(self):
        """将检测报告格式化为纯文本"""
        if not self.report:
            return ''
        r = self.report
        lines = []
        lines.append('=' * 50)
        lines.append('         交通事件检测报告')
        lines.append('=' * 50)
        lines.append(f'  模型类型:         {r["model_type"]}')
        lines.append(f'  模型大小:')
        lines.append(f'    {r["model_type"]}:       {r["model_size"]["yolo_mb"]} MB')
        lines.append(f'    DeepSORT:        {r["model_size"]["deepsort_mb"]} MB')
        lines.append(f'    总计:            {r["model_size"]["total_mb"]} MB')
        lines.append(f'  速度:')
        lines.append(f'    FPS:             {r["speed"]["fps"]}')
        lines.append(f'    平均推理时间:    {r["speed"]["avg_inference_ms"]} ms')
        lines.append(f'  帧处理延迟:')
        lines.append(f'    平均:            {r["latency"]["avg_ms"]} ms')
        lines.append(f'    最小:            {r["latency"]["min_ms"]} ms')
        lines.append(f'    最大:            {r["latency"]["max_ms"]} ms')
        lines.append(f'  资源占用:')
        lines.append(f'    CPU 平均:        {r["resource"]["cpu_avg_pct"]} %')
        lines.append(f'    内存 平均:       {r["resource"]["mem_avg_mb"]:.0f} MB')
        lines.append(f'    内存 峰值:       {r["resource"]["mem_peak_mb"]:.0f} MB')
        lines.append(f'  检测统计:')
        lines.append(f'    总帧数:          {r["detection"]["total_frames"]}')
        lines.append(f'    检出帧数:        {r["detection"]["frames_with_detection"]} ({r["detection"]["detection_rate_pct"]}%)')
        lines.append(f'    总检测框数:      {r["detection"]["total_detections"]}')
        lines.append(f'    平均每帧检测:    {r["detection"]["avg_det_per_frame"]}')
        lines.append(f'    单帧最大检测:    {r["detection"]["max_det_per_frame"]}')
        lines.append(f'    跟踪目标总数:    {r["detection"]["total_track_ids"]}')
        lines.append(f'    检测类别数:      {r["detection"]["num_classes"]}')
        if r["detection"]["class_detail"]:
            lines.append(f'    检测类别:        {r["detection"]["class_detail"]}')
        lines.append(f'  检测置信度:')
        lines.append(f'    平均:            {r["confidence"]["avg"]}')
        lines.append(f'    最小:            {r["confidence"]["min"]}')
        lines.append(f'    最大:            {r["confidence"]["max"]}')
        lines.append(f'  交通事件统计:')
        lines.append(f'    停车事件:        {r["events"]["parking"]}')
        lines.append(f'    低速事件:        {r["events"]["slow"]}')
        lines.append(f'    逆行事件:        {r["events"]["wrong_way"]}')
        lines.append(f'    入侵事件:        {r["events"]["intrusion"]}')
        lines.append(f'    拥堵帧数:        {r["events"]["congestion_frames"]}')
        lines.append(f'    事件总计:        {r["events"]["total"]}')
        if 'frame_sampling' in r:
            fs = r['frame_sampling']
            lines.append(f'  降频采样:')
            lines.append(f'    跳帧间隔:        {fs["skip_frames"]}')
            lines.append(f'    总帧数:          {fs["total_frames"]}')
            lines.append(f'    实际处理帧数:    {fs["processed_frames"]}')
            lines.append(f'    跳过帧数:        {fs["skipped_frames"]}')
            lines.append(f'    跳帧率:          {fs["skip_rate_pct"]}%')
            lines.append(f'    有效帧率比:      {fs["effective_fps_ratio"]}')
        lines.append(f'  总耗时:            {r["total_time_s"]} s')
        if 'resource_constraint' in r:
            rc = r['resource_constraint']
            lines.append(f'  资源约束:')
            lines.append(f'    设备预设:        {rc["preset"]}')
            lines.append(f'    最大线程:        {rc["max_threads"]}')
            lines.append(f'    内存上限:        {rc["memory_limit_mb"]}MB')
            lines.append(f'    目标FPS:         {rc["target_fps"]}')
            lines.append(f'    延迟注入:        {rc["delay_per_frame_s"]}s/帧')
        lines.append('=' * 50)
        return '\n'.join(lines)


# 全局单例
detection_service = DetectionService()
