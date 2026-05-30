# limit the number of cpus used by high performance libraries

import os
import warnings
os.environ["KMP_DUPLICATE_LIB_OK"]="TRUE"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import sys
# 基于脚本所在目录计算 yolov5 路径
_TRACK_DIR = os.path.dirname(os.path.abspath(__file__))
_yolov5_path = os.path.join(_TRACK_DIR, '..', 'yolov5')
if _yolov5_path not in sys.path:
    sys.path.append(_yolov5_path)

from infrastructure.yolov5.models.experimental import attempt_load
from infrastructure.yolov5.utils.downloads import attempt_download
from infrastructure.yolov5.models.common import DetectMultiBackend
from infrastructure.yolov5.utils.datasets import LoadImages, LoadStreams
from infrastructure.yolov5.utils.general import LOGGER, check_img_size, increment_path, non_max_suppression, scale_coords, check_imshow, xyxy2xywh
from infrastructure.yolov5.utils.torch_utils import select_device, time_sync
from infrastructure.yolov5.utils.plots import Annotator, colors

from infrastructure.deep_sort_pytorch.utils.parser import get_config
from infrastructure.deep_sort_pytorch.deep_sort import DeepSort

from infrastructure.helper.zone_drawer_helper import ZoneDrawerHelper
from infrastructure.helper.frame_sampler_helper import FrameSampler
from infrastructure.helper.resource_constraint_helper import ResourceConstraint
from infrastructure.detectors.parking_detector import ParkingDetector
from infrastructure.detectors.congestion_detector import CongestionDetector
from infrastructure.detectors.wrong_way_detector import WrongWayDetector
from infrastructure.detectors.intrusion_detector import IntrusionDetector

import platform
import shutil
from pathlib import Path
import cv2
import numpy as np
import time
import psutil

import torch
import torch.backends.cudnn as cudnn


class Tracker:
    def __init__(self, source, yolo_weights, deep_sort_config, deep_sort_weights,
                 output='inference/output', conf_thres=0.35, iou_thres=0.5,
                 classes=None, imgsz=640, device='', show_vid=False, save_vid=True,
                 upper_ratio=0.4, lower_ratio=0.9231,
                 parking_min_displacement=5.0, parking_consecutive_frames=30,
                 speed_threshold=3.0, congestion_count=3, congestion_history=10,
                 wrong_way_direction=None, wrong_way_frames=5, wrong_way_displacement=2.0,
                 roi_points=None, model_type='auto', frame_skip=0,
                 frame_callback=None,
                 resource_constraint=None,
                 stop_event=None):
        self.source = source
        self.yolo_weights = yolo_weights
        self.deep_sort_config = deep_sort_config
        self.deep_sort_weights = deep_sort_weights
        self.output = output
        self.conf_thres = conf_thres
        self.iou_thres = iou_thres
        self.classes = classes
        self.imgsz = [imgsz, imgsz] if isinstance(imgsz, int) else imgsz
        self.device_str = device
        self.show_vid = show_vid
        self.save_vid = save_vid
        self.upper_ratio = upper_ratio
        self.lower_ratio = lower_ratio
        self.parking_min_displacement = parking_min_displacement
        self.parking_consecutive_frames = parking_consecutive_frames
        self.speed_threshold = speed_threshold
        self.congestion_count = congestion_count
        self.congestion_history = congestion_history
        self.wrong_way_direction = wrong_way_direction
        self.wrong_way_frames = wrong_way_frames
        self.wrong_way_displacement = wrong_way_displacement
        self.roi_points = roi_points
        self.model_type = model_type
        self.frame_skip = frame_skip
        self.frame_callback = frame_callback
        self.resource_constraint = resource_constraint
        self.stop_event = stop_event

    def _build_frame_data(self, frame_idx, im0, frame_start, process,
                          parking_detector, congestion_detector,
                          wrong_way_detector, intrusion_detector,
                          current_ids, outputs, names):
        """构建单帧的回调数据（事件信息 + 性能指标）"""
        latency_ms = (time_sync() - frame_start) * 1000
        cpu_pct = process.cpu_percent()
        mem_rss = process.memory_info().rss / (1024 * 1024)

        tracks = []
        if outputs is not None and len(outputs) > 0:
            for output in outputs:
                track_id = int(output[4])
                cls = int(output[5])
                c = cls
                events = {
                    'is_parked': parking_detector.is_parked.get(track_id, False),
                    'is_slow': congestion_detector.is_slow.get(track_id, False),
                    'is_wrong_way': wrong_way_detector.is_wrong_way.get(track_id, False) if wrong_way_detector else False,
                    'is_intruding': intrusion_detector.is_intruding.get(track_id, False) if intrusion_detector else False,
                }
                _names_dict = dict(enumerate(names)) if isinstance(names, list) else names
                tracks.append({
                    'track_id': track_id,
                    'class_id': cls,
                    'class_name': _names_dict.get(c, f'class_{c}'),
                    'bbox': output[0:4].tolist() if hasattr(output[0:4], 'tolist') else list(output[0:4]),
                    'events': events,
                })

        congestion_status = {}
        if congestion_detector:
            congestion_status = {
                'is_congested': congestion_detector.is_congested,
                'slow_count': congestion_detector.slow_count,
                'status_text': congestion_detector.get_status_text() if hasattr(congestion_detector, 'get_status_text') else '',
            }

        return {
            'frame_idx': frame_idx,
            'latency_ms': round(latency_ms, 1),
            'cpu_percent': round(cpu_pct, 1),
            'mem_mb': round(mem_rss, 1),
            'tracks': tracks,
            'congestion': congestion_status,
            'wrong_way_count': len(wrong_way_detector.get_wrong_way_ids()) if wrong_way_detector else 0,
            'intrusion_count': intrusion_detector.intrusion_count if intrusion_detector else 0,
            'track_count': len(outputs) if outputs is not None else 0,
        }

    @staticmethod
    def _auto_detect_model_type(weights_path):
        """根据权重文件自动识别模型类型 (yolov5 / yolov8)"""
        basename = os.path.basename(weights_path).lower()

        # 文件名包含 yolov8
        if 'yolov8' in basename:
            return 'yolov8'

        # Ultralytics 格式的 YOLOv5 模型 (如 yolov5nu.pt, yolov5su.pt)
        name_without_ext = os.path.splitext(basename)[0]
        if 'yolov5' in name_without_ext and name_without_ext.endswith('u'):
            return 'yolov8'

        # 检查检查点结构: ultralytics 保存模型对象，YOLOv5 原生保存 state_dict
        try:
            ckpt = torch.load(weights_path, map_location='cpu')
            if isinstance(ckpt, dict) and 'model' in ckpt:
                model_data = ckpt['model']
                if not isinstance(model_data, dict):
                    return 'yolov8'
        except Exception:
            pass

        return 'yolov5'

    def detect(self):
        # 应用资源约束（必须在加载模型之前）
        if self.resource_constraint:
            self.resource_constraint.apply()

        source = self.source
        yolo_weights = self.yolo_weights
        deep_sort_weights = self.deep_sort_weights
        out = self.output
        imgsz = self.imgsz
        show_vid = self.show_vid
        save_vid = self.save_vid

        # 确定模型类型
        model_type = self.model_type
        if model_type == 'auto':
            model_type = self._auto_detect_model_type(yolo_weights)
        LOGGER.info(f'模型类型: {model_type.upper()}')

        zone_drawer = ZoneDrawerHelper()
        parking_detector = ParkingDetector(
            min_displacement=self.parking_min_displacement,
            consecutive_frames=self.parking_consecutive_frames,
        )
        congestion_detector = CongestionDetector(
            speed_threshold=self.speed_threshold,
            congestion_count=self.congestion_count,
            history_length=self.congestion_history,
        )
        wrong_way_detector = WrongWayDetector(
            normal_direction=self.wrong_way_direction,
            min_frames=self.wrong_way_frames,
            min_displacement=self.wrong_way_displacement,
        ) if self.wrong_way_direction else None
        intrusion_detector = IntrusionDetector(
            roi_points=self.roi_points,
        ) if self.roi_points else None

        frame_sampler = FrameSampler(skip_frames=self.frame_skip)

        webcam = source == '0' or source.startswith(
            'rtsp') or source.startswith('http') or source.endswith('.txt')

        # initialize deepsort
        cfg = get_config()
        cfg.merge_from_file(self.deep_sort_config)
        cfg.DEEPSORT.REID_CKPT = deep_sort_weights
        attempt_download(deep_sort_weights, repo='mikel-brostrom/Yolov5_DeepSort_Pytorch')
        use_cuda = torch.cuda.is_available()
        deepsort = DeepSort(cfg.DEEPSORT.REID_CKPT,
                            max_dist=cfg.DEEPSORT.MAX_DIST, min_confidence=cfg.DEEPSORT.MIN_CONFIDENCE,
                            max_iou_distance=cfg.DEEPSORT.MAX_IOU_DISTANCE,
                            max_age=cfg.DEEPSORT.MAX_AGE, n_init=cfg.DEEPSORT.N_INIT, nn_budget=cfg.DEEPSORT.NN_BUDGET,
                            use_cuda=use_cuda)

        # ===== 根据模型类型初始化 =====
        if model_type == 'yolov8':
            try:
                from ultralytics import YOLO
            except ImportError:
                raise ImportError(
                    "使用 YOLOv8 模型需要安装 ultralytics: pip install ultralytics")

            yolo_model = YOLO(yolo_weights)
            names = yolo_model.names
            device = select_device(self.device_str)
            half = use_cuda
            stride = 32
            pt, jit = True, False
            _imgsz_for_load = imgsz
        else:
            device = select_device(self.device_str)
            half = device.type != 'cpu'
            model = DetectMultiBackend(yolo_weights, device=device, dnn=False)
            stride, names, pt, jit = model.stride, model.names, model.pt, model.jit
            _imgsz_for_load = check_img_size(imgsz, s=stride)
            half &= pt and device.type != 'cpu'
            if pt:
                model.model.half() if half else model.model.float()
            # Warmup
            if pt and device.type != 'cpu':
                model(torch.zeros(1, 3, *_imgsz_for_load).to(device).type_as(next(model.model.parameters())))

        if not os.path.exists(out):
            os.makedirs(out)

        # Set Dataloader
        vid_path, vid_writer = None, None
        if show_vid:
            show_vid = check_imshow()

        if webcam:
            cudnn.benchmark = True
            dataset = LoadStreams(source, img_size=_imgsz_for_load, stride=stride, auto=pt and not jit)
            bs = len(dataset)
        else:
            dataset = LoadImages(source, img_size=_imgsz_for_load, stride=stride, auto=pt and not jit)
            bs = 1
        vid_path, vid_writer = [None] * bs, [None] * bs

        save_path = str(Path(out))

        # 性能监控
        process = psutil.Process(os.getpid())
        total_start = time_sync()
        frame_latencies = []
        _cpu_mem_samples = []
        dt, seen = [0.0, 0.0, 0.0], 0

        # 检测统计
        total_detections = 0           # 所有帧的检测框总数（NMS 后）
        all_confidences = []           # 所有检测框的置信度
        detected_classes = set()       # 检测到的类别 ID 集合
        all_track_ids = set()          # 所有出现过的跟踪 ID
        total_parked = 0               # 累计停车事件数（独立事件，非帧累加）
        total_slow = 0                 # 累计低速事件数（独立事件）
        total_wrong_way = 0            # 累计逆行事件数（独立事件）
        total_intrusion = 0            # 累计入侵事件数（独立事件）
        congestion_frames = 0          # 拥堵事件数（独立事件）
        # 上一帧的事件状态，用于检测状态转换（False→True 才计为一次新事件）
        prev_parked_ids = set()
        prev_slow_ids = set()
        prev_wrong_way_ids = set()
        prev_intruding_ids = set()
        prev_congested = False
        frames_with_detection = 0      # 有检测结果的帧数
        max_det_per_frame = 0          # 单帧最大检测数

        # 帧延迟注入辅助函数
        _rc = self.resource_constraint
        def _record_frame_latency(start_time):
            """记录帧延迟，并按需注入模拟延迟"""
            elapsed = (time_sync() - start_time) * 1000
            frame_latencies.append(elapsed)
            if _rc and _rc._delay_per_frame > 0:
                _rc.inject_delay(elapsed / 1000.0)

        for frame_idx, (path, img, im0s, vid_cap, s) in enumerate(dataset):
            # 检查外部停止信号
            if self.stop_event and self.stop_event.is_set():
                LOGGER.info('检测被用户停止')
                break

            frame_start = time_sync()
            t1 = time_sync()
            img_shape = None  # YOLOv5 预处理后的张量尺寸，供 scale_coords 使用
            frame_height = im0s.shape[0] if not webcam else im0s[0].shape[0]
            frame_width = im0s.shape[1] if not webcam else im0s[0].shape[1]
            upper_line = int(frame_height * self.upper_ratio)
            lower_line = int(frame_height * self.lower_ratio)
            middle_line = frame_width // 2

            # ===== 降频采样：跳帧时仅用 Kalman 预测，但仍更新跟踪+事件检测 =====
            skip_this_frame = frame_sampler.enabled and not frame_sampler.should_process(frame_idx)

            if skip_this_frame and not frame_sampler.has_last_detections:
                # 首帧即跳帧且无缓存，只能跳过
                deepsort.increment_ages()
                for i in range(bs):
                    if webcam:
                        p_skip, im0_skip = path[i], im0s[i].copy()
                    else:
                        p_skip, im0_skip = path, im0s.copy()
                    if save_vid:
                        if vid_writer[i] is not None:
                            vid_writer[i].write(im0_skip)
                    if show_vid:
                        cv2.imshow(p_skip, im0_skip)
                        if cv2.waitKey(1) == ord('q'):
                            raise StopIteration
                _record_frame_latency(frame_start)
                _cpu_mem_samples.append((process.cpu_percent(), process.memory_info().rss))
                continue

            # ===== 推理 (根据模型类型分支) =====
            if skip_this_frame:
                # 跳过 YOLO 推理，后续用 deepsort.predict_only() 获取预测位置
                pred = None
            elif model_type == 'yolov8':
                t2 = time_sync()
                dt[0] += t2 - t1

                # YOLOv8 直接在原始帧上推理，内部完成预处理+NMS+坐标还原
                _yolo_device = self.device_str if self.device_str else None
                if webcam:
                    preds = []
                    for j in range(len(path)):
                        results = yolo_model(im0s[j], conf=self.conf_thres, iou=self.iou_thres,
                                             classes=self.classes, imgsz=self.imgsz,
                                             device=_yolo_device, half=half, verbose=False)
                        boxes = results[0].boxes
                        if len(boxes) > 0:
                            preds.append(torch.cat([boxes.xyxy, boxes.conf.unsqueeze(1),
                                                     boxes.cls.unsqueeze(1)], dim=1))
                        else:
                            preds.append(torch.zeros((0, 6)))
                    pred = preds
                else:
                    results = yolo_model(im0s, conf=self.conf_thres, iou=self.iou_thres,
                                         classes=self.classes, imgsz=self.imgsz,
                                         device=_yolo_device, half=half, verbose=False)
                    boxes = results[0].boxes
                    if len(boxes) > 0:
                        det_tensor = torch.cat([boxes.xyxy, boxes.conf.unsqueeze(1),
                                                 boxes.cls.unsqueeze(1)], dim=1)
                    else:
                        det_tensor = torch.zeros((0, 6))
                    pred = [det_tensor]

                t3 = time_sync()
                dt[1] += t3 - t2
                dt[2] += 0  # NMS 已包含在 YOLOv8 推理内部
            else:
                # YOLOv5 预处理
                img_tensor = torch.from_numpy(img).to(device)
                img_tensor = img_tensor.half() if half else img_tensor.float()
                img_tensor /= 255.0
                if img_tensor.ndimension() == 3:
                    img_tensor = img_tensor.unsqueeze(0)
                # 保存预处理后的张量形状，供 scale_coords 使用
                img_shape = img_tensor.shape[2:]
                t2 = time_sync()
                dt[0] += t2 - t1

                # Inference
                pred = model(img_tensor, augment=False, visualize=False)
                t3 = time_sync()
                dt[1] += t3 - t2

                # NMS
                pred = non_max_suppression(pred, self.conf_thres, self.iou_thres, self.classes, False, max_det=1000)
                dt[2] += time_sync() - t3

            # ===== 检测结果处理 =====
            if skip_this_frame:
                # ---- 降频跳帧：仅用 Kalman 预测位置，仍更新跟踪+事件检测 ----
                seen += 1
                if webcam:
                    p, im0 = path[0], im0s[0].copy()
                else:
                    p, im0 = path, im0s.copy()

                cur_save_path = str(Path(out) / Path(p).name)
                annotator = Annotator(im0, line_width=2, pil=not ascii)
                zone_drawer.draw(im0, frame_width=frame_width, frame_height=frame_height,
                                 upper_ratio=self.upper_ratio, lower_ratio=self.lower_ratio)
                if intrusion_detector:
                    intrusion_detector.draw_roi(im0)

                # 跳帧时不做 YOLO 推理，仅用 DeepSORT Kalman 预测位置
                outputs = deepsort.predict_only(im0)

                if len(outputs) > 0:
                    current_ids = set()
                    for output in outputs:
                        bboxes = output[0:4]
                        track_id = output[4]
                        cls = output[5]
                        c = int(cls)
                        current_ids.add(track_id)
                        all_track_ids.add(track_id)

                        is_parked = parking_detector.update(track_id, bboxes)
                        is_slow = congestion_detector.update(track_id, bboxes)
                        is_wrong_way = wrong_way_detector.update(track_id, bboxes) if wrong_way_detector else False
                        is_intruding = intrusion_detector.update(track_id, bboxes) if intrusion_detector else False

                        status_parts = []
                        if is_wrong_way:
                            status_parts.append("WRONG WAY")
                        if is_intruding:
                            status_parts.append("INTRUSION")
                        if is_parked:
                            status_parts.append("PARKED")
                        elif is_slow:
                            status_parts.append("SLOW")
                        status = " ".join(status_parts)
                        label = f'{names[c]}- id {track_id} {status}'.strip()
                        if is_intruding:
                            color = (0, 165, 255)
                        elif is_wrong_way:
                            color = (255, 0, 255)
                        elif is_parked:
                            color = (0, 0, 255)
                        elif is_slow:
                            color = (255, 200, 0)
                        else:
                            color = colors(c, True)
                        annotator.box_label(bboxes, label, color=color)

                    parked_ids = set(parking_detector.get_parked_ids())
                    for tid in list(parked_ids - current_ids):
                        parking_detector.remove(tid)
                    for tid in list(set(congestion_detector.is_slow.keys()) - current_ids):
                        congestion_detector.remove(tid)
                    if wrong_way_detector:
                        for tid in list(set(wrong_way_detector.is_wrong_way.keys()) - current_ids):
                            wrong_way_detector.remove(tid)
                    if intrusion_detector:
                        for tid in list(set(intrusion_detector.is_intruding.keys()) - current_ids):
                            intrusion_detector.remove(tid)

                    congestion_detector.check_congestion()
                    if congestion_detector.is_congested and not prev_congested:
                        congestion_frames += 1
                    prev_congested = congestion_detector.is_congested
                    wrong_way_ids = set(wrong_way_detector.get_wrong_way_ids()) & current_ids if wrong_way_detector else set()
                    # 状态转换计数：仅 False→True 计为新事件
                    new_parked = (parked_ids & current_ids) - prev_parked_ids
                    total_parked += len(new_parked)
                    prev_parked_ids = parked_ids & current_ids
                    cur_slow_ids = set(congestion_detector.is_slow.keys()) & current_ids
                    total_slow += len(cur_slow_ids - prev_slow_ids)
                    prev_slow_ids = cur_slow_ids
                    if wrong_way_detector:
                        total_wrong_way += len(wrong_way_ids - prev_wrong_way_ids)
                        prev_wrong_way_ids = wrong_way_ids.copy()
                    if intrusion_detector:
                        cur_intruding_ids = set(intrusion_detector.is_intruding.keys()) & current_ids
                        total_intrusion += len(cur_intruding_ids - prev_intruding_ids)
                        prev_intruding_ids = cur_intruding_ids

                    congestion_text = congestion_detector.get_status_text()
                    if congestion_text:
                        cv2.putText(im0, congestion_text, (10, 50),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                                    (0, 0, 255) if congestion_detector.is_congested else (0, 165, 255), 2)
                    if wrong_way_ids:
                        cv2.putText(im0, f"WRONG WAY: {len(wrong_way_ids)} vehicle(s)", (10, 80),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 0, 255), 2)
                    if intrusion_detector:
                        intrusion_count = intrusion_detector.check_intrusion()
                        if intrusion_count > 0:
                            cv2.putText(im0, f"INTRUSION: {intrusion_count} vehicle(s)", (10, 110),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 165, 255), 2)

                # 输出 & 保存
                im0 = annotator.result()
                if show_vid:
                    cv2.imshow(p, im0)
                    if cv2.waitKey(1) == ord('q'):
                        raise StopIteration
                if save_vid:
                    vi = 0  # 非摄像头模式只有一个流
                    if vid_path[vi] != cur_save_path:
                        vid_path[vi] = cur_save_path
                        if isinstance(vid_writer[vi], cv2.VideoWriter):
                            vid_writer[vi].release()
                        fps = vid_cap.get(cv2.CAP_PROP_FPS) if vid_cap else 30
                        w = int(vid_cap.get(cv2.CAP_PROP_FRAME_WIDTH)) if vid_cap else im0.shape[1]
                        h = int(vid_cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) if vid_cap else im0.shape[0]
                        if not vid_cap:
                            cur_save_path += '.mp4'
                        vid_writer[vi] = cv2.VideoWriter(cur_save_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                    vid_writer[vi].write(im0)
                # Web 回调：跳帧帧也推送
                _skip_cpu_pct = None
                if self.frame_callback:
                    _skip_current_ids = set()
                    _skip_outputs = outputs if len(outputs) > 0 else None
                    if _skip_outputs is not None:
                        for output in _skip_outputs:
                            _skip_current_ids.add(int(output[4]))
                    skip_frame_data = self._build_frame_data(
                        frame_idx, im0, frame_start, process,
                        parking_detector, congestion_detector,
                        wrong_way_detector, intrusion_detector,
                        _skip_current_ids, _skip_outputs, names)
                    self.frame_callback(im0, skip_frame_data)
                    _skip_cpu_pct = skip_frame_data['cpu_percent']
                _record_frame_latency(frame_start)
                _cpu_mem_samples.append((_skip_cpu_pct if _skip_cpu_pct is not None else process.cpu_percent(), process.memory_info().rss))
                continue
            # ---- 降频跳帧结束 ----

            # ===== 正常检测处理 (YOLOv5 / YOLOv8) =====
            for i, det in enumerate(pred):
                seen += 1
                if webcam:
                    p, im0, frame = path[i], im0s[i].copy(), dataset.count
                else:
                    p, im0, frame = path, im0s.copy(), getattr(dataset, 'frame', 0)

                cur_save_path = str(Path(out) / Path(p).name)

                annotator = Annotator(im0, line_width=2, pil=not ascii)

                # draw zones
                zone_drawer.draw(im0, frame_width=frame_width, frame_height=frame_height,
                                 upper_ratio=self.upper_ratio, lower_ratio=self.lower_ratio)
                # draw ROI
                if intrusion_detector:
                    intrusion_detector.draw_roi(im0)

                if det is not None and len(det):
                    # YOLOv5 需要 scale_coords 还原到原始分辨率，YOLOv8 已在原始分辨率
                    if model_type == 'yolov5':
                        det[:, :4] = scale_coords(img_shape, det[:, :4], im0.shape).round()

                    # 统计: NMS 后原始检测数、置信度、类别
                    total_detections += len(det)
                    all_confidences.extend(det[:, 4].cpu().numpy().tolist())
                    detected_classes.update(det[:, 5].cpu().numpy().astype(int).tolist())
                    frames_with_detection += 1
                    max_det_per_frame = max(max_det_per_frame, len(det))

                    xywhs = xyxy2xywh(det[:, 0:4])
                    confs = det[:, 4]
                    clss = det[:, 5]

                    xywhs = np.asarray(xywhs.cpu())
                    confs = np.asarray(confs.cpu())
                    clss = np.asarray(clss.cpu())

                    # filter out objects outside the used zone
                    row_indexes_delete = []
                    for idx, cord in enumerate(xywhs):
                        if (cord[1] + cord[3]) < upper_line or cord[1] > lower_line:
                            row_indexes_delete.append(idx)
                    xywhs = np.delete(xywhs, row_indexes_delete, axis=0)
                    confs = np.delete(confs, row_indexes_delete)
                    clss = np.delete(clss, row_indexes_delete)

                    # 保存区域过滤后的检测结果供降频跳帧复用
                    frame_sampler.update_detections(xywhs, confs, clss)

                    if len(xywhs) > 0:
                        xywhs = torch.tensor(xywhs)
                        confs = torch.tensor(confs)
                        clss = torch.tensor(clss)

                        outputs = deepsort.update(xywhs.cpu(), confs.cpu(), clss.cpu(), im0)
                    else:
                        outputs = np.array([])
                        # 区域过滤后无检测，需要推进跟踪器（update 未被调用）
                        deepsort.increment_ages()

                    # Visualize deepsort outputs
                    # 获取 tracker 中所有活跃轨迹（含 Tentative），用于事件检测和清理
                    tracker_ids = set()
                    for t in deepsort.tracker.tracks:
                        if not t.is_deleted():
                            tracker_ids.add(t.track_id)

                    if len(outputs) > 0:
                        current_ids = set()
                        for output in outputs:
                            bboxes = output[0:4]
                            track_id = output[4]
                            cls = output[5]
                            c = int(cls)
                            current_ids.add(track_id)
                            all_track_ids.add(track_id)

                            # 停车检测
                            is_parked = parking_detector.update(track_id, bboxes)
                            # 拥堵检测（每辆车的速度更新）
                            is_slow = congestion_detector.update(track_id, bboxes)
                            # 逆行检测
                            is_wrong_way = wrong_way_detector.update(track_id, bboxes) if wrong_way_detector else False
                            # 入侵检测
                            is_intruding = intrusion_detector.update(track_id, bboxes) if intrusion_detector else False

                            status_parts = []
                            if is_wrong_way:
                                status_parts.append("WRONG WAY")
                            if is_intruding:
                                status_parts.append("INTRUSION")
                            if is_parked:
                                status_parts.append("PARKED")
                            elif is_slow:
                                status_parts.append("SLOW")
                            status = " ".join(status_parts)
                            label = f'{names[c]}- id {track_id} {status}'.strip()
                            # 入侵橙色边框，逆行紫色边框，停车红色边框，低速蓝色边框，正常默认颜色
                            if is_intruding:
                                color = (0, 165, 255)
                            elif is_wrong_way:
                                color = (255, 0, 255)
                            elif is_parked:
                                color = (0, 0, 255)
                            elif is_slow:
                                color = (255, 200, 0)
                            else:
                                color = colors(c, True)
                            annotator.box_label(bboxes, label, color=color)

                        # 更新被输出过滤掉的轨迹（Tentative 等）的事件检测器,
                        # 防止它们因不在 current_ids 中被错误清理而重置状态
                        extra_ids = tracker_ids - current_ids
                        for tid in extra_ids:
                            # 从 tracker 中取出 Kalman 预测的 bbox
                            for t in deepsort.tracker.tracks:
                                if t.track_id == tid:
                                    tlwh = t.to_tlwh()
                                    ex1, ey1, ex2, ey2 = deepsort._tlwh_to_xyxy(tlwh)
                                    ebbox = [ex1, ey1, ex2, ey2]
                                    break
                            else:
                                continue
                            parking_detector.update(tid, ebbox)
                            congestion_detector.update(tid, ebbox)
                            if wrong_way_detector:
                                wrong_way_detector.update(tid, ebbox)
                            if intrusion_detector:
                                intrusion_detector.update(tid, ebbox)

                        # 清除已消失目标的检测记录（基于 tracker 所有活跃轨迹）
                        parked_ids = set(parking_detector.get_parked_ids())
                        for tid in list(parked_ids - tracker_ids):
                            parking_detector.remove(tid)
                        for tid in list(set(congestion_detector.is_slow.keys()) - tracker_ids):
                            congestion_detector.remove(tid)
                        if wrong_way_detector:
                            for tid in list(set(wrong_way_detector.is_wrong_way.keys()) - tracker_ids):
                                wrong_way_detector.remove(tid)
                        if intrusion_detector:
                            for tid in list(set(intrusion_detector.is_intruding.keys()) - tracker_ids):
                                intrusion_detector.remove(tid)

                        # 拥堵判定（所有车辆更新完毕后）
                        congestion_detector.check_congestion()
                        if congestion_detector.is_congested and not prev_congested:
                            congestion_frames += 1
                        prev_congested = congestion_detector.is_congested
                        wrong_way_ids = set(wrong_way_detector.get_wrong_way_ids()) & tracker_ids if wrong_way_detector else set()
                        # 状态转换计数：仅 False→True 计为新事件
                        new_parked = (parked_ids & tracker_ids) - prev_parked_ids
                        total_parked += len(new_parked)
                        prev_parked_ids = parked_ids & tracker_ids
                        cur_slow_ids = set(congestion_detector.is_slow.keys()) & tracker_ids
                        total_slow += len(cur_slow_ids - prev_slow_ids)
                        prev_slow_ids = cur_slow_ids
                        if wrong_way_detector:
                            total_wrong_way += len(wrong_way_ids - prev_wrong_way_ids)
                            prev_wrong_way_ids = wrong_way_ids.copy()
                        if intrusion_detector:
                            cur_intruding_ids = set(intrusion_detector.is_intruding.keys()) & tracker_ids
                            total_intrusion += len(cur_intruding_ids - prev_intruding_ids)
                            prev_intruding_ids = cur_intruding_ids
                        congestion_text = congestion_detector.get_status_text()
                        if congestion_text:
                            cv2.putText(im0, congestion_text, (10, 50),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                                        (0, 0, 255) if congestion_detector.is_congested else (0, 165, 255),
                                        2)

                        # 逆行提示
                        if wrong_way_ids:
                            cv2.putText(im0, f"WRONG WAY: {len(wrong_way_ids)} vehicle(s)", (10, 80),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 0, 255), 2)

                        # 入侵提示
                        if intrusion_detector:
                            intrusion_count = intrusion_detector.check_intrusion()
                            if intrusion_count > 0:
                                cv2.putText(im0, f"INTRUSION: {intrusion_count} vehicle(s)", (10, 110),
                                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 165, 255), 2)

                        LOGGER.info("{}: {} vehicles, {} parked, {} slow, {} wrong_way, {} intrusion, congested={}".format(
                            s, len(outputs), len(parked_ids & tracker_ids),
                            congestion_detector.slow_count, len(wrong_way_ids),
                            intrusion_detector.intrusion_count if intrusion_detector else 0,
                            congestion_detector.is_congested))
                    else:
                        # 无 YOLO 检测结果时，仍需更新 tracker 中已有轨迹的事件检测器
                        if tracker_ids:
                            for tid in list(tracker_ids):
                                for t in deepsort.tracker.tracks:
                                    if t.track_id == tid:
                                        tlwh = t.to_tlwh()
                                        ex1, ey1, ex2, ey2 = deepsort._tlwh_to_xyxy(tlwh)
                                        ebbox = [ex1, ey1, ex2, ey2]
                                        break
                                else:
                                    continue
                                parking_detector.update(tid, ebbox)
                                congestion_detector.update(tid, ebbox)
                                if wrong_way_detector:
                                    wrong_way_detector.update(tid, ebbox)
                                if intrusion_detector:
                                    intrusion_detector.update(tid, ebbox)

                            # 及时清理已消失的轨迹
                            parked_ids = set(parking_detector.get_parked_ids())
                            for tid in list(parked_ids - tracker_ids):
                                parking_detector.remove(tid)
                            for tid in list(set(congestion_detector.is_slow.keys()) - tracker_ids):
                                congestion_detector.remove(tid)
                            if wrong_way_detector:
                                for tid in list(set(wrong_way_detector.is_wrong_way.keys()) - tracker_ids):
                                    wrong_way_detector.remove(tid)
                            if intrusion_detector:
                                for tid in list(set(intrusion_detector.is_intruding.keys()) - tracker_ids):
                                    intrusion_detector.remove(tid)

                            congestion_detector.check_congestion()
                            if congestion_detector.is_congested and not prev_congested:
                                congestion_frames += 1
                            prev_congested = congestion_detector.is_congested
                            cur_parked_ids = set(parking_detector.get_parked_ids()) & tracker_ids
                            total_parked += len(cur_parked_ids - prev_parked_ids)
                            prev_parked_ids = cur_parked_ids
                            cur_slow_ids = set(congestion_detector.is_slow.keys()) & tracker_ids
                            total_slow += len(cur_slow_ids - prev_slow_ids)
                            prev_slow_ids = cur_slow_ids
                            if wrong_way_detector:
                                cur_wrong_ids = set(wrong_way_detector.get_wrong_way_ids()) & tracker_ids
                                total_wrong_way += len(cur_wrong_ids - prev_wrong_way_ids)
                                prev_wrong_way_ids = cur_wrong_ids.copy()
                            if intrusion_detector:
                                cur_intruding_ids = set(intrusion_detector.is_intruding.keys()) & tracker_ids
                                total_intrusion += len(cur_intruding_ids - prev_intruding_ids)
                                prev_intruding_ids = cur_intruding_ids
                    # 注意：update() 已调用时不再调 increment_ages()，
                    # 否则会删除 update() 中刚匹配的 Tentative 轨迹，
                    # 导致轨迹永远无法升级为 Confirmed

                # Stream results
                im0 = annotator.result()
                if show_vid:
                    cv2.imshow(p, im0)
                    if cv2.waitKey(1) == ord('q'):
                        raise StopIteration

                # Save results
                if save_vid:
                    if vid_path[i] != cur_save_path:
                        vid_path[i] = cur_save_path
                        if isinstance(vid_writer[i], cv2.VideoWriter):
                            vid_writer[i].release()
                        if vid_cap:
                            fps = vid_cap.get(cv2.CAP_PROP_FPS)
                            w = int(vid_cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                            h = int(vid_cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        else:
                            fps, w, h = 30, im0.shape[1], im0.shape[0]
                            cur_save_path += '.mp4'

                        vid_writer[i] = cv2.VideoWriter(cur_save_path, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                    vid_writer[i].write(im0)

                # Web 回调：推送标注帧 + 事件数据
                _cpu_pct_sample = None
                if self.frame_callback:
                    # 使用 tracker 所有活跃轨迹（含 Tentative），保证事件数据完整
                    _cb_ids = set()
                    for t in deepsort.tracker.tracks:
                        if not t.is_deleted():
                            _cb_ids.add(t.track_id)
                    _outputs = outputs if len(outputs) > 0 else None
                    frame_data = self._build_frame_data(
                        frame_idx, im0, frame_start, process,
                        parking_detector, congestion_detector,
                        wrong_way_detector, intrusion_detector,
                        _cb_ids, _outputs, names)
                    self.frame_callback(im0, frame_data)
                    _cpu_pct_sample = frame_data['cpu_percent']

                # 记录帧处理延迟和资源占用
                _record_frame_latency(frame_start)
                _cpu_mem_samples.append((_cpu_pct_sample if _cpu_pct_sample is not None else process.cpu_percent(), process.memory_info().rss))

        # Print results
        total_time = time_sync() - total_start
        t = tuple(x / seen * 1E3 for x in dt) if seen > 0 else (0, 0, 0)
        if model_type == 'yolov8':
            LOGGER.info(f'Speed: %.1fms total (pre-process+inference+NMS integrated) per image at shape {(1, 3, *imgsz)}' % (t[0] + t[1]))
        else:
            LOGGER.info(f'Speed: %.1fms pre-process, %.1fms inference, %.1fms NMS per image at shape {(1, 3, *imgsz)}' % t)

        # ========== 性能报告 ==========
        fps = seen / total_time if total_time > 0 else 0
        avg_inference = t[0] + t[1] if model_type == 'yolov8' else t[1]
        avg_latency = np.mean(frame_latencies) if frame_latencies else 0
        max_latency = np.max(frame_latencies) if frame_latencies else 0
        min_latency = np.min(frame_latencies) if frame_latencies else 0

        # 模型大小
        yolo_size_mb = os.path.getsize(yolo_weights) / (1024 * 1024)
        deepsort_size_mb = os.path.getsize(deep_sort_weights) / (1024 * 1024)

        # CPU / 内存（取采样平均值）
        cpu_avg = np.mean([s[0] for s in _cpu_mem_samples]) if _cpu_mem_samples else 0
        mem_avg_mb = np.mean([s[1] for s in _cpu_mem_samples]) / (1024 * 1024) if _cpu_mem_samples else 0
        mem_peak_mb = max(s[1] for s in _cpu_mem_samples) / (1024 * 1024) if _cpu_mem_samples else 0

        model_label = 'YOLOv8' if model_type == 'yolov8' else 'YOLOv5'

        # 检测统计汇总
        avg_conf = np.mean(all_confidences) if all_confidences else 0
        min_conf = np.min(all_confidences) if all_confidences else 0
        max_conf = np.max(all_confidences) if all_confidences else 0
        avg_det_per_frame = total_detections / seen if seen > 0 else 0
        detection_rate = frames_with_detection / seen * 100 if seen > 0 else 0
        total_events = total_parked + total_slow + total_wrong_way + total_intrusion + congestion_frames

        # 类别名映射 (YOLOv5 names 为列表，YOLOv8 为字典)
        _names_dict = dict(enumerate(names)) if isinstance(names, list) else names
        class_name_map = {}
        for cid in sorted(detected_classes):
            class_name_map[cid] = _names_dict.get(cid, f'class_{cid}')

        # 构建结构化报告数据
        class_detail = ", ".join(f"{name}(id={cid})" for cid, name in class_name_map.items()) if class_name_map else ""

        report = {
            'model_type': model_label,
            'model_size': {
                'yolo_mb': round(float(yolo_size_mb), 1),
                'deepsort_mb': round(float(deepsort_size_mb), 1),
                'total_mb': round(float(yolo_size_mb + deepsort_size_mb), 1),
            },
            'speed': {
                'fps': round(float(fps), 1),
                'avg_inference_ms': round(float(avg_inference), 1),
            },
            'latency': {
                'avg_ms': round(float(avg_latency), 1),
                'min_ms': round(float(min_latency), 1),
                'max_ms': round(float(max_latency), 1),
            },
            'resource': {
                'cpu_avg_pct': round(float(cpu_avg), 1),
                'mem_avg_mb': round(float(mem_avg_mb), 0),
                'mem_peak_mb': round(float(mem_peak_mb), 0),
            },
            'detection': {
                'total_frames': int(seen),
                'frames_with_detection': int(frames_with_detection),
                'detection_rate_pct': round(float(detection_rate), 1),
                'total_detections': int(total_detections),
                'avg_det_per_frame': round(float(avg_det_per_frame), 1),
                'max_det_per_frame': int(max_det_per_frame),
                'total_track_ids': int(len(all_track_ids)),
                'num_classes': int(len(detected_classes)),
                'class_detail': class_detail,
            },
            'confidence': {
                'avg': round(float(avg_conf), 3),
                'min': round(float(min_conf), 3),
                'max': round(float(max_conf), 3),
            },
            'events': {
                'parking': int(total_parked),
                'slow': int(total_slow),
                'wrong_way': int(total_wrong_way),
                'intrusion': int(total_intrusion),
                'congestion_frames': int(congestion_frames),
                'total': int(total_events),
            },
            'total_time_s': round(float(total_time), 1),
        }

        if frame_sampler.enabled:
            sampler_summary = frame_sampler.get_summary()
            report['frame_sampling'] = {
                'skip_frames': int(frame_sampler.skip_frames),
                'total_frames': int(sampler_summary['total_frames']),
                'processed_frames': int(sampler_summary['processed_frames']),
                'skipped_frames': int(sampler_summary['skipped_frames']),
                'skip_rate_pct': round(float(sampler_summary['skip_rate']), 1),
                'effective_fps_ratio': round(float(sampler_summary['effective_fps_ratio']), 2),
            }

        if self.resource_constraint and self.resource_constraint.is_active:
            rc_cfg = self.resource_constraint.get_config_dict()
            report['resource_constraint'] = {
                'preset': rc_cfg['preset_name'] or rc_cfg['device_preset'],
                'max_threads': rc_cfg['max_threads'],
                'memory_limit_mb': rc_cfg['memory_limit_mb'],
                'target_fps': rc_cfg['target_fps'],
                'delay_per_frame_s': rc_cfg['delay_per_frame_s'],
            }

        # 控台打印（保留原有格式）
        print("\n" + "=" * 60)
        print("             性能报告 (Performance Report)")
        print("=" * 60)
        print(f"  模型类型:         {model_label}")
        print(f"  模型大小:")
        print(f"    {model_label}:       {yolo_size_mb:.1f} MB")
        print(f"    DeepSORT:        {deepsort_size_mb:.1f} MB")
        print(f"    总计:            {yolo_size_mb + deepsort_size_mb:.1f} MB")
        print(f"  速度:")
        print(f"    FPS:             {fps:.1f}")
        print(f"    平均推理时间:    {avg_inference:.1f} ms")
        print(f"  帧处理延迟:")
        print(f"    平均:            {avg_latency:.1f} ms")
        print(f"    最小:            {min_latency:.1f} ms")
        print(f"    最大:            {max_latency:.1f} ms")
        print(f"  资源占用:")
        print(f"    CPU 平均:        {cpu_avg:.1f} %")
        print(f"    内存 平均:       {mem_avg_mb:.0f} MB")
        print(f"    内存 峰值:       {mem_peak_mb:.0f} MB")
        print(f"  检测统计:")
        print(f"    总帧数:          {seen}")
        print(f"    检出帧数:        {frames_with_detection} ({detection_rate:.1f}%)")
        print(f"    总检测框数:      {total_detections}")
        print(f"    平均每帧检测:    {avg_det_per_frame:.1f}")
        print(f"    单帧最大检测:    {max_det_per_frame}")
        print(f"    跟踪目标总数:    {len(all_track_ids)}")
        print(f"    检测类别数:      {len(detected_classes)}")
        if class_name_map:
            print(f"    检测类别:        {class_detail}")
        print(f"  检测置信度:")
        print(f"    平均:            {avg_conf:.3f}")
        print(f"    最小:            {min_conf:.3f}")
        print(f"    最大:            {max_conf:.3f}")
        print(f"  交通事件统计:")
        print(f"    停车事件:        {total_parked}")
        print(f"    低速事件:        {total_slow}")
        print(f"    逆行事件:        {total_wrong_way}")
        print(f"    入侵事件:        {total_intrusion}")
        print(f"    拥堵事件:        {congestion_frames}")
        print(f"    事件总计:        {total_events}")
        if frame_sampler.enabled:
            print(f"  降频采样:")
            print(f"    跳帧间隔:        {frame_sampler.skip_frames} (每 {frame_sampler.skip_frames + 1} 帧处理 1 帧)")
            print(f"    总帧数:          {sampler_summary['total_frames']}")
            print(f"    实际处理帧数:    {sampler_summary['processed_frames']}")
            print(f"    跳过帧数:        {sampler_summary['skipped_frames']}")
            print(f"    跳帧率:          {sampler_summary['skip_rate']:.1f}%")
            print(f"    有效帧率比:      {sampler_summary['effective_fps_ratio']:.2f}")
        print(f"  总耗时:            {total_time:.1f} s")
        if self.resource_constraint and self.resource_constraint.is_active:
            print(f"  资源约束:")
            print(f"    设备预设:        {rc_cfg['preset_name'] or rc_cfg['device_preset']}")
            print(f"    最大线程:        {rc_cfg['max_threads']}")
            print(f"    内存上限:        {rc_cfg['memory_limit_mb']}MB")
            print(f"    目标FPS:         {rc_cfg['target_fps']}")
            print(f"    延迟注入:        {rc_cfg['delay_per_frame_s']}s/帧")
        print("=" * 60 + "\n")

        if save_vid:
            print(f'Results saved to {os.getcwd()}{os.sep}{out}')
            if platform.system() == 'Darwin':
                os.system('open ' + out)

        return report
