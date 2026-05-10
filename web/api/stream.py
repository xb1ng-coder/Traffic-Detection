"""实时视频流与事件推送 API"""
import json
import queue
import time
from flask import Blueprint, Response
from web.detection_service import detection_service

stream_bp = Blueprint('stream', __name__)


@stream_bp.route('/api/stream/video')
def video_stream():
    """MJPEG 实时视频流"""
    def generate():
        while detection_service.is_running:
            frame = detection_service.get_latest_frame()
            if frame is not None:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            time.sleep(0.033)  # ~30fps
        # 发送最后一帧
        frame = detection_service.get_latest_frame()
        if frame is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

    return Response(generate(),
                    mimetype='multipart/x-mixed-replace; boundary=frame',
                    headers={'Cache-Control': 'no-cache',
                             'X-Accel-Buffering': 'no'})


@stream_bp.route('/api/stream/events')
def event_stream():
    """SSE 实时事件流"""
    client_queue = queue.Queue(maxsize=100)
    detection_service.add_sse_client(client_queue)

    def generate():
        try:
            while True:
                try:
                    data = client_queue.get(timeout=30)
                    yield f"data: {data}\n\n"
                    # 检测结束信号
                    parsed = json.loads(data)
                    if parsed.get('type') == 'detection_end':
                        break
                except queue.Empty:
                    # 心跳
                    yield f": heartbeat\n\n"
        finally:
            detection_service.remove_sse_client(client_queue)

    return Response(generate(),
                    mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache',
                             'X-Accel-Buffering': 'no',
                             'Connection': 'keep-alive'})
