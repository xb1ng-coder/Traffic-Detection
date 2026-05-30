"""检测控制 API"""
import os
from flask import Blueprint, request, jsonify, send_file
from web.detection_service import detection_service

detection_bp = Blueprint('detection', __name__)


# ===== 检测参数配置元数据 =====
DETECTION_PARAMS = {
    'model': {
        'label': '基本设置',
        'params': {
            'model_type': {
                'label': '模型类型',
                'type': 'select',
                'default': 'auto',
                'options': [
                    {'value': 'auto', 'label': '自动识别'},
                    {'value': 'yolov5', 'label': 'YOLOv5'},
                    {'value': 'yolov8', 'label': 'YOLOv8'},
                ],
                'description': '检测模型类型，auto 会根据权重文件名自动判断',
            },
            'conf_thres': {
                'label': '置信度阈值',
                'type': 'slider',
                'default': 0.35,
                'min': 0.05,
                'max': 0.95,
                'step': 0.05,
                'description': 'YOLO 检测置信度阈值，越高过滤越严格',
            },
            'iou_thres': {
                'label': 'IoU 阈值',
                'type': 'slider',
                'default': 0.5,
                'min': 0.1,
                'max': 0.95,
                'step': 0.05,
                'description': 'NMS IoU 阈值，越低去重越严格',
            },
            'frame_skip': {
                'label': '降频跳帧数',
                'type': 'number',
                'default': 0,
                'min': 0,
                'max': 30,
                'description': '每隔 N 帧处理 1 帧，0=每帧都处理',
            },
            'upper_ratio': {
                'label': '上边界比例',
                'type': 'slider',
                'default': 0.4,
                'min': 0,
                'max': 1,
                'step': 0.01,
                'description': '检测区域上边界 (比例值 0~1)',
            },
            'lower_ratio': {
                'label': '下边界比例',
                'type': 'slider',
                'default': 0.9231,
                'min': 0,
                'max': 1,
                'step': 0.01,
                'description': '检测区域下边界 (比例值 0~1)',
            },
        },
    },
    'parking': {
        'label': '停车检测',
        'params': {
            'parking_min_displacement': {
                'label': '位移阈值(px)',
                'type': 'number',
                'default': 5.0,
                'min': 0,
                'max': 100,
                'step': 0.5,
                'description': '低于此像素位移视为未移动',
            },
            'parking_consecutive_frames': {
                'label': '连续帧数',
                'type': 'number',
                'default': 30,
                'min': 1,
                'max': 300,
                'description': '连续未移动帧数超过此值判定为停车',
            },
        },
    },
    'congestion': {
        'label': '拥堵检测',
        'params': {
            'speed_threshold': {
                'label': '低速阈值(px/帧)',
                'type': 'number',
                'default': 3.0,
                'min': 0.1,
                'max': 50,
                'step': 0.5,
                'description': '平均速度低于此值视为低速',
            },
            'congestion_count': {
                'label': '拥堵车辆数',
                'type': 'number',
                'default': 3,
                'min': 1,
                'max': 50,
                'description': '低速车辆数 >= 此值判定为拥堵',
            },
            'congestion_history': {
                'label': '历史帧数',
                'type': 'number',
                'default': 10,
                'min': 1,
                'max': 100,
                'description': '计算平均速度的历史帧窗口',
            },
        },
    },
    'wrong_way': {
        'label': '逆行检测',
        'params': {
            'wrong_way_direction': {
                'label': '正常行驶方向',
                'type': 'select',
                'default': '',
                'options': [
                    {'value': '', 'label': '不启用'},
                    {'value': 'left', 'label': '向左'},
                    {'value': 'right', 'label': '向右'},
                    {'value': 'up', 'label': '向上'},
                    {'value': 'down', 'label': '向下'},
                ],
                'description': '设置正常行驶方向，反向运动判定为逆行',
            },
            'wrong_way_frames': {
                'label': '连续帧数',
                'type': 'number',
                'default': 5,
                'min': 1,
                'max': 100,
                'description': '连续反向运动帧数 >= 此值判定为逆行',
            },
            'wrong_way_displacement': {
                'label': '最小位移(px)',
                'type': 'number',
                'default': 2.0,
                'min': 0,
                'max': 50,
                'step': 0.5,
                'description': '每帧位移需超过此值才计入方向判断',
            },
        },
    },
    'intrusion': {
        'label': '区域入侵',
        'params': {
            'roi': {
                'label': 'ROI 区域',
                'type': 'text',
                'default': '',
                'placeholder': 'x1,y1;x2,y2;x3,y3;...',
                'description': '入侵检测区域多边形顶点，不填则不启用',
            },
        },
    },
    'resource': {
        'label': '资源约束',
        'params': {
            'device_preset': {
                'label': '设备预设',
                'type': 'select',
                'default': '',
                'options': [  # 动态填充
                ],
                'description': '模拟目标边缘设备的 CPU/内存约束',
            },
            'max_threads': {
                'label': '最大线程数',
                'type': 'number',
                'default': None,
                'min': 1,
                'max': 128,
                'description': '限制 CPU 并行线程数 (覆盖预设值)',
            },
            'memory_limit_mb': {
                'label': '内存上限(MB)',
                'type': 'number',
                'default': None,
                'min': 256,
                'max': 65536,
                'description': '限制内存使用上限 (覆盖预设值)',
            },
            'target_fps': {
                'label': '目标帧率',
                'type': 'number',
                'default': None,
                'min': 0.5,
                'max': 120,
                'step': 0.5,
                'description': '注入帧间延迟模拟目标 FPS (覆盖预设值)',
            },
            'cpu_affinity': {
                'label': 'CPU 亲和性',
                'type': 'text',
                'default': '',
                'placeholder': '0,1,2',
                'description': '逗号分隔的 CPU 核心列表 (仅 Linux 有效)',
            },
        },
    },
}


def _get_available_models():
    """扫描 models/ 目录，返回所有 .pt 文件名（不含扩展名）"""
    import os
    project_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    models_dir = os.path.join(project_dir, 'models')
    models = []
    if os.path.isdir(models_dir):
        for f in sorted(os.listdir(models_dir)):
            if f.endswith('.pt') and os.path.isfile(os.path.join(models_dir, f)):
                models.append(f[:-3])  # 去掉 .pt 后缀
    return models


def _get_params_with_presets():
    """获取包含设备预设选项的完整参数配置"""
    import copy
    params = copy.deepcopy(DETECTION_PARAMS)
    # 设备预设
    try:
        from infrastructure.helper.resource_constraint_helper import DEVICE_PRESETS
        preset_options = [{'value': '', 'label': '不启用'}]
        for key, preset in DEVICE_PRESETS.items():
            desc = f"{preset['name']} ({preset.get('description', '')})"
            preset_options.append({'value': key, 'label': desc})
        params['resource']['params']['device_preset']['options'] = preset_options
    except ImportError:
        params['resource']['params']['device_preset']['options'] = [{'value': '', 'label': '不启用'}]
    # 模型类型：动态扫描 models/ 目录
    model_options = [{'value': 'auto', 'label': '自动识别'}]
    for name in _get_available_models():
        model_options.append({'value': name, 'label': name})
    params['model']['params']['model_type']['options'] = model_options
    return params


@detection_bp.route('/api/detection/params', methods=['GET'])
def get_params():
    """获取检测参数配置元数据（含默认值、设备预设等）"""
    return jsonify(_get_params_with_presets())


@detection_bp.route('/api/detection/models', methods=['GET'])
def get_models():
    """获取可用的 YOLO 模型列表（models/ 目录下的 .pt 文件）"""
    return jsonify({'models': _get_available_models()})


@detection_bp.route('/api/detection/start', methods=['POST'])
def start_detection():
    """启动检测任务"""
    data = request.get_json() or {}
    video_path = data.get('video_path', '')

    if not video_path:
        return jsonify({'error': '请指定视频路径'}), 400

    import os
    if not os.path.isfile(video_path):
        return jsonify({'error': f'视频文件不存在: {video_path}'}), 400

    # 提取可选参数
    kwargs = {}
    for key in ['yolo_weights', 'deep_sort_weights', 'conf_thres', 'iou_thres',
                'parking_min_displacement', 'parking_consecutive_frames',
                'speed_threshold', 'congestion_count', 'congestion_history',
                'wrong_way_direction', 'wrong_way_frames', 'wrong_way_displacement',
                'roi', 'upper_ratio', 'lower_ratio', 'model_type', 'frame_skip',
                'device_preset', 'max_threads', 'memory_limit_mb', 'cpu_affinity',
                'target_fps']:
        if key in data:
            kwargs[key] = data[key]

    # 保存检测视频选项
    kwargs['save_video'] = bool(data.get('save_video', False))

    success, message = detection_service.start_detection(video_path, **kwargs)
    if success:
        return jsonify({'message': message, 'status': detection_service.status})
    else:
        return jsonify({'error': message}), 409


@detection_bp.route('/api/detection/stop', methods=['POST'])
def stop_detection():
    """停止检测任务"""
    success, message = detection_service.stop_detection()
    if success:
        return jsonify({'message': message, 'status': detection_service.status})
    else:
        return jsonify({'error': message}), 400


@detection_bp.route('/api/detection/status', methods=['GET'])
def get_status():
    """获取检测状态"""
    return jsonify({
        'status': detection_service.status,
        'video_name': detection_service.video_name,
        'error_msg': detection_service.error_msg,
        'stats': detection_service.stats,
        'output_video_available': bool(detection_service.output_video_path),
        'report_available': bool(detection_service.report),
    })


@detection_bp.route('/api/detection/stats', methods=['GET'])
def get_stats():
    """获取详细统计信息"""
    return jsonify({
        'stats': detection_service.stats,
        'chart_data': detection_service.get_chart_data(),
        'events': detection_service.get_latest_events(),
    })


@detection_bp.route('/api/detection/output-video', methods=['GET'])
def download_output_video():
    """下载检测后的输出视频"""
    video_path = detection_service.output_video_path
    if not video_path or not os.path.isfile(video_path):
        return jsonify({'error': '检测输出视频不存在'}), 404

    filename = os.path.basename(video_path)
    # 生成下载文件名：原文件名前加 detected_ 前缀
    name, ext = os.path.splitext(filename)
    download_name = f'detected_{name}{ext}'

    return send_file(
        video_path,
        mimetype='video/mp4',
        as_attachment=True,
        download_name=download_name,
    )


@detection_bp.route('/api/detection/report', methods=['GET'])
def get_report():
    """获取检测报告"""
    if not detection_service.report:
        return jsonify({'error': '检测报告不存在'}), 404
    return jsonify({
        'report': detection_service.report,
        'report_text': detection_service.get_report_text(),
    })
