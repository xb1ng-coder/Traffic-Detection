# Vehicle Tracking

基于 YOLOv5 + DeepSORT 的车辆检测、跟踪与交通事件检测系统。

<p>
<img src="videos/example3.gif" width="500"/>
</p>

## 功能概览

| 功能 | 说明 | 默认状态 |
|------|------|----------|
| 车辆检测 | YOLOv5 检测 bicycle/car/motorcycle/bus/truck | 始终启用 |
| 目标跟踪 | DeepSORT 多目标跟踪 (Kalman + ReID) | 始终启用 |
| 停车检测 | 连续 N 帧位移 < 阈值 → PARKED | 始终启用 |
| 低速/拥堵检测 | 平均速度 < 阈值 → 低速；多车低速 → 拥堵 | 始终启用 |
| 逆行检测 | 运动方向与设定方向相反 → WRONG WAY | 默认关闭 |
| 区域入侵检测 | 车辆进入指定 ROI 区域 → INTRUSION | 默认关闭 |
| 性能报告 | 检测结束后输出 FPS、推理时间、CPU/内存占用等 | 始终启用 |

## 环境配置

### 1. 创建虚拟环境

```bash
python -m venv venv
source venv/bin/activate   # macOS/Linux
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 模型文件

确保以下模型文件存在：

```
models/
├── yolov5s.pt       # YOLOv5s 检测模型
└── ckpt.t7          # DeepSORT ReID 模型 (OSNet)
```

## 快速开始

```bash
# 基本用法：输入视频 → 检测跟踪 → 保存结果
python application/main/app_track.py --source videos/test.mp4

# 实时显示检测画面
python application/main/app_track.py --source videos/test.mp4 --show

# 使用便捷脚本
bash run_track.sh videos/test.mp4 --show
```

## 命令行参数

### 基础参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--source` | str | **必填** | 输入视频文件路径 (mp4/avi) |
| `--output` | str | 自动 | 输出视频保存目录 |
| `--show` | flag | False | 实时显示检测跟踪画面 |
| `--upper-ratio` | float | 0.4 | 顶部 UNUSED 区域比例 (0~1) |
| `--lower-ratio` | float | 0.9231 | 底部 UNUSED 区域比例 (0~1) |

### 停车检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--parking-displacement` | float | 5.0 | 位移阈值 (像素)，低于此值视为未移动 |
| `--parking-frames` | int | 30 | 连续未移动帧数阈值，超过判定为停车 |

### 低速/拥堵检测

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--speed-threshold` | float | 3.0 | 低速阈值 (像素/帧) |
| `--congestion-count` | int | 3 | 低速车辆数 >= 此值判定为拥堵 |
| `--congestion-history` | int | 10 | 计算平均速度的历史帧数 |

### 逆行检测（默认关闭，需手动启用）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--wrong-way-direction` | str | None | 启用逆行检测，设定正常方向 (left/right/up/down) |
| `--wrong-way-frames` | int | 5 | 连续逆行帧数阈值 |
| `--wrong-way-displacement` | float | 2.0 | 最小位移阈值 (像素) |

### 区域入侵检测（默认关闭，需手动启用）

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--roi` | str | None | 启用入侵检测，ROI 顶点格式: "x1,y1;x2,y2;x3,y3;..." |

## 使用示例

```bash
# 基础运行
python application/main/app_track.py --source videos/test.mp4 --show

# 调整检测区域（去除上下无关区域）
python application/main/app_track.py --source videos/test.mp4 --show \
    --upper-ratio 0.2 --lower-ratio 0.85

# 启用逆行检测（正常方向为 →）
python application/main/app_track.py --source videos/test.mp4 --show \
    --wrong-way-direction right

# 启用区域入侵检测
python application/main/app_track.py --source videos/test.mp4 --show \
    --roi "100,200;500,200;500,600;100,600"

# 同时启用所有检测功能
python application/main/app_track.py --source videos/test.mp4 --show \
    --upper-ratio 0.3 --lower-ratio 0.9 \
    --wrong-way-direction up \
    --roi "200,100;600,100;600,400;200,400" \
    --parking-displacement 3.0 --parking-frames 20 \
    --speed-threshold 2.0 --congestion-count 4
```

## 可视化效果

### 事件标注

| 事件 | 标签 | 边框颜色 | 说明 |
|------|------|----------|------|
| 逆行 | WRONG WAY | 紫色 | 运动方向与设定方向相反 |
| 入侵 | INTRUSION | 橙色 | 车辆中心进入 ROI 区域 |
| 停车 | PARKED | 红色 | 连续 N 帧几乎无位移 |
| 低速 | SLOW | 蓝色 | 平均速度低于阈值 |

### 画面叠加

- 顶部/底部灰色半透明 UNUSED ZONE
- ROI 区域黄色半透明填充 + 边框
- 画面左上角事件统计文字（拥堵/逆行/入侵）
- 每辆车标注: `类别- id N [状态]`

### 性能报告

检测结束后自动输出：

```
=======================================================
             性能报告 (Performance Report)
=======================================================
  模型大小:
    YOLOv5:        14.1 MB
    DeepSORT:      44.3 MB
  速度:
    FPS:           12.3
    平均推理时间:  45.2 ms
  帧处理延迟:
    平均:          78.5 ms
  资源占用:
    CPU 平均:      125.3 %
    内存 平均:     512 MB
    内存 峰值:     580 MB
=======================================================
```

## 项目结构

```
Vehicle-tracking/
├── models/                          # 模型权重
│   ├── yolov5s.pt                   # YOLOv5 检测模型
│   └── ckpt.t7                      # DeepSORT ReID 模型
├── settings/
│   └── deep_sort.yaml               # DeepSORT 配置
├── videos/                          # 测试视频
├── application/main/
│   ├── app_track.py                 # 主入口脚本
│   ├── infrastructure/
│   │   ├── handlers/
│   │   │   └── track.py             # 核心跟踪逻辑
│   │   ├── detectors/
│   │   │   ├── parking_detector.py  # 停车检测器
│   │   │   ├── congestion_detector.py # 低速/拥堵检测器
│   │   │   ├── wrong_way_detector.py  # 逆行检测器
│   │   │   └── intrusion_detector.py  # 区域入侵检测器
│   │   ├── helper/
│   │   │   └── zone_drawer_helper.py  # 区域绘制工具
│   │   ├── yolov5/                  # YOLOv5 推理代码
│   │   └── deep_sort_pytorch/       # DeepSORT 跟踪代码
│   ├── inference/output/            # 输出视频目录
│   └── util/
│       └── common.py                # 通用工具函数
├── run_track.sh                     # 便捷运行脚本
├── requirements.txt                 # Python 依赖
└── README.md
```

## 技术架构

```
输入视频 → YOLOv5 检测 → DeepSORT 跟踪 → 事件检测 → 可视化 + 输出
              │                │               │
              │                │               ├─ 停车检测
              │                │               ├─ 低速/拥堵检测
              │                │               ├─ 逆行检测 (可选)
              │                │               └─ 区域入侵检测 (可选)
              │                │
              │                └─ Kalman 滤波 + ReID 特征匹配
              │
              └─ NMS → [x,y,w,h, conf, class]
```

## 检测类别

| ID | 类别 |
|----|------|
| 1  | bicycle (自行车) |
| 2  | car (汽车) |
| 3  | motorcycle (摩托车) |
| 5  | bus (公交车) |
| 7  | truck (卡车) |
