#!/bin/bash
# Vehicle Tracking 运行脚本
# 用法: bash run_track.sh <视频文件路径> [--show] [其他参数]
# 示例:
#   bash run_track.sh videos/test.mp4              # 仅保存结果视频
#   bash run_track.sh videos/test.mp4 --show       # 实时显示 + 保存结果视频

cd "$(dirname "$0")"
source venv/bin/activate

if [ -z "$1" ]; then
    echo "用法: bash run_track.sh <视频文件路径> [--show] [其他参数]"
    echo "示例: bash run_track.sh videos/test.mp4 --show"
    exit 1
fi

python application/main/app_track.py --source "$@"
