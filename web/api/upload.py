"""视频上传 API"""
import os
from flask import Blueprint, request, jsonify

upload_bp = Blueprint('upload', __name__)

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'videos'))

ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'flv', 'wmv'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@upload_bp.route('/api/upload', methods=['POST'])
def upload_video():
    """上传视频文件"""
    if 'file' not in request.files:
        return jsonify({'error': '未找到上传文件'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': f'不支持的文件格式，允许: {", ".join(ALLOWED_EXTENSIONS)}'}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filepath = os.path.join(UPLOAD_DIR, file.filename)

    # 避免文件名冲突
    if os.path.exists(filepath):
        name, ext = os.path.splitext(file.filename)
        counter = 1
        while os.path.exists(filepath):
            filepath = os.path.join(UPLOAD_DIR, f'{name}_{counter}{ext}')
            counter += 1

    file.save(filepath)
    return jsonify({
        'message': '上传成功',
        'filepath': filepath,
        'filename': os.path.basename(filepath),
    })


@upload_bp.route('/api/videos', methods=['GET'])
def list_videos():
    """列出可用的视频文件"""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    videos = []
    for f in sorted(os.listdir(UPLOAD_DIR)):
        if allowed_file(f):
            full_path = os.path.join(UPLOAD_DIR, f)
            videos.append({
                'filename': f,
                'filepath': full_path,
                'size_mb': round(os.path.getsize(full_path) / (1024 * 1024), 1),
            })
    return jsonify({'videos': videos})
