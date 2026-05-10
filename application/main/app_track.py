import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import sys
import argparse

# 基于脚本所在目录设置路径，确保从任意位置运行都能正确导入
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..'))
sys.path.insert(0, os.path.join(SCRIPT_DIR, 'infrastructure', 'yolov5'))
sys.path.insert(0, SCRIPT_DIR)

import torch
from infrastructure.handlers.track import Tracker
from infrastructure.detectors.intrusion_detector import parse_roi_string

# python application/main/app_track.py --source videos/test.mp4 --show

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Vehicle Tracking with YOLOv5 + Deep Sort')
    parser.add_argument('--source', type=str, required=True,
                        help='输入视频文件路径 (支持 mp4/avi 等格式)')
    parser.add_argument('--yolo-weights', type=str, default=None,
                        help='YOLOv5 模型权重路径 (默认: models/yolov5s.pt)')
    parser.add_argument('--deep-sort-weights', type=str, default=None,
                        help='DeepSORT ReID 模型权重路径 (默认: models/ckpt.t7)')
    parser.add_argument('--model-type', type=str, default='auto',
                        choices=['auto', 'yolov5', 'yolov8'],
                        help='检测模型类型: auto=自动识别, yolov5, yolov8 (默认: auto)')
    parser.add_argument('--output', type=str, default=None,
                        help='输出视频保存目录 (默认: inference/output)')
    parser.add_argument('--show', action='store_true',
                        help='实时显示检测跟踪画面')
    parser.add_argument('--parking-displacement', type=float, default=5.0,
                        help='停车检测位移阈值(像素)，低于此值视为未移动 (默认: 5.0)')
    parser.add_argument('--parking-frames', type=int, default=30,
                        help='停车检测连续帧数阈值，超过此值判定为停车 (默认: 30)')
    parser.add_argument('--speed-threshold', type=float, default=3.0,
                        help='低速检测速度阈值(像素/帧)，平均速度低于此值视为低速 (默认: 3.0)')
    parser.add_argument('--congestion-count', type=int, default=3,
                        help='拥堵车辆数阈值，低速车辆数 >= 此值判定为拥堵 (默认: 3)')
    parser.add_argument('--congestion-history', type=int, default=10,
                        help='拥堵检测计算平均速度的历史帧数 (默认: 10)')
    parser.add_argument('--wrong-way-direction', type=str, default=None,
                        help='启用逆行检测并设定正常行驶方向 (left/right/up/down)，不设置则不启用')
    parser.add_argument('--wrong-way-frames', type=int, default=5,
                        help='逆行检测连续帧数阈值，连续反向运动帧数 >= 此值判定为逆行 (默认: 5)')
    parser.add_argument('--wrong-way-displacement', type=float, default=2.0,
                        help='逆行检测最小位移阈值(像素)，每帧位移需超过此值才计入方向判断 (默认: 2.0)')
    parser.add_argument('--roi', type=str, default=None,
                        help='启用区域入侵检测，指定ROI多边形顶点，格式: "x1,y1;x2,y2;x3,y3;..."，不设置则不启用')
    parser.add_argument('--upper-ratio', type=float, default=0.4,
                        help='顶部 UNUSED 区域比例 (0~1, 默认: 0.4)')
    parser.add_argument('--lower-ratio', type=float, default=0.9231,
                        help='底部 UNUSED 区域比例 (0~1, 默认: 0.9231)')
    parser.add_argument('--frame-skip', type=int, default=0,
                        help='降频跳帧数，0=每帧都处理(默认)，N=每隔N帧处理1帧 (如: 1=50%降频, 2=67%降频)')
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if not os.path.isfile(source):
        print(f"错误: 视频文件不存在 -> {source}")
        sys.exit(1)

    # 基于项目目录解析模型和配置路径（支持命令行覆盖）
    yolo_weights = os.path.abspath(args.yolo_weights) if args.yolo_weights else os.path.join(PROJECT_DIR, 'models', 'yolov5s.pt')
    deep_sort_weights = os.path.abspath(args.deep_sort_weights) if args.deep_sort_weights else os.path.join(PROJECT_DIR, 'models', 'ckpt.t7')
    deep_sort_config = os.path.join(PROJECT_DIR, 'settings', 'deep_sort.yaml')
    output = args.output or os.path.join(SCRIPT_DIR, 'inference', 'output')

    print(f"输入视频: {source}")
    print(f"输出目录: {output}")
    print(f"停车检测: 位移阈值={args.parking_displacement}px, 连续帧数={args.parking_frames}")
    print(f"拥堵检测: 低速阈值={args.speed_threshold}px/帧, 拥堵车辆数={args.congestion_count}, 历史帧数={args.congestion_history}")
    if args.wrong_way_direction:
        print(f"逆行检测: 正常方向={args.wrong_way_direction}, 连续帧数={args.wrong_way_frames}, 最小位移={args.wrong_way_displacement}px")
    else:
        print("逆行检测: 未启用")
    if args.roi:
        print(f"区域入侵检测: ROI={args.roi}")
    else:
        print("区域入侵检测: 未启用")
    print(f"检测区域: 上边界={args.upper_ratio}, 下边界={args.lower_ratio}")
    if args.frame_skip > 0:
        print(f"降频采样: 跳帧间隔={args.frame_skip} (每 {args.frame_skip + 1} 帧处理 1 帧)")
    else:
        print("降频采样: 未启用")
    print(f"YOLO模型: {yolo_weights} (类型: {args.model_type})")
    print(f"DeepSort模型: {deep_sort_weights}")

    # 检测类别: 1=bicycle, 2=car, 3=motorcycle, 5=bus, 7=truck
    tracker = Tracker(
        source=source,
        yolo_weights=yolo_weights,
        deep_sort_config=deep_sort_config,
        deep_sort_weights=deep_sort_weights,
        output=output,
        conf_thres=0.35,
        iou_thres=0.5,
        classes=[1, 2, 3, 5, 7],
        imgsz=640,
        device='',
        show_vid=args.show,
        save_vid=True,
        parking_min_displacement=args.parking_displacement,
        parking_consecutive_frames=args.parking_frames,
        speed_threshold=args.speed_threshold,
        congestion_count=args.congestion_count,
        congestion_history=args.congestion_history,
        wrong_way_direction=args.wrong_way_direction,
        wrong_way_frames=args.wrong_way_frames,
        wrong_way_displacement=args.wrong_way_displacement,
        roi_points=parse_roi_string(args.roi) if args.roi else None,
        upper_ratio=args.upper_ratio,
        lower_ratio=args.lower_ratio,
        model_type=args.model_type,
        frame_skip=args.frame_skip,
    )

    with torch.no_grad():
        tracker.detect()
