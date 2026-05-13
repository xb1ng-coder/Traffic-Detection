"""检测控制 API"""
from flask import Blueprint, request, jsonify
from web.detection_service import detection_service

detection_bp = Blueprint('detection', __name__)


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
        return jsonify({'message': message})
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
    })


@detection_bp.route('/api/detection/stats', methods=['GET'])
def get_stats():
    """获取详细统计信息"""
    return jsonify({
        'stats': detection_service.stats,
        'chart_data': detection_service.get_chart_data(),
        'events': detection_service.get_latest_events(),
    })
