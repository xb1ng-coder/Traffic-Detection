#!/bin/bash
# 交通事件检测 Web 可视化系统启动脚本

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# 激活虚拟环境
source venv/bin/activate

echo ""
echo "=================================================="
echo "  交通事件检测 Web 可视化系统"
echo "=================================================="
echo ""
echo "  后端地址: http://localhost:5000"
echo "  前端开发: cd web/frontend && npm run dev"
echo "  (开发模式前端运行在 http://localhost:3000)"
echo ""
echo "=================================================="
echo ""

# 启动 Flask 后端
python -m web.app
