"""Flask Web 应用入口"""
import os
import sys

# 确保项目根目录在 sys.path 中
PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)
APP_MAIN_DIR = os.path.join(PROJECT_DIR, 'application', 'main')
if APP_MAIN_DIR not in sys.path:
    sys.path.insert(0, APP_MAIN_DIR)

import numpy as np
from flask import Flask, send_from_directory
from flask_cors import CORS
from flask.json.provider import DefaultJSONProvider

from web.api.upload import upload_bp
from web.api.detection import detection_bp
from web.api.stream import stream_bp


class NumpyJSONProvider(DefaultJSONProvider):
    """支持 numpy 类型的 Flask JSON 编码器"""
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


def create_app():
    app = Flask(__name__,
                static_folder=os.path.join(os.path.dirname(__file__), 'frontend', 'dist'),
                static_url_path='')
    app.json = NumpyJSONProvider(app)

    # 跨域支持（开发时前端运行在 Vite dev server）
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # 注册 API 蓝图
    app.register_blueprint(upload_bp)
    app.register_blueprint(detection_bp)
    app.register_blueprint(stream_bp)

    # 前端路由 fallback（Vue Router history 模式）
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        dist_dir = os.path.join(os.path.dirname(__file__), 'frontend', 'dist')
        if path and os.path.exists(os.path.join(dist_dir, path)):
            return send_from_directory(dist_dir, path)
        return send_from_directory(dist_dir, 'index.html')

    return app


if __name__ == '__main__':
    app = create_app()
    print("\n" + "=" * 50)
    print("  交通事件检测 Web 可视化系统")
    print("  访问地址: http://localhost:8000")
    print("=" * 50 + "\n")
    app.run(host='0.0.0.0', port=8000, debug=False, threaded=True)
