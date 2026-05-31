# Vehicle Tracking

基于 YOLOv5 + DeepSORT 的车辆检测、跟踪与交通事件检测系统。支持**命令行**和 **Web 可视化**两种运行模式。

- **命令行模式** — 对视频文件直接运行检测，支持实时预览和结果导出，适合批量处理和分析
- **Web 模式** — Vue 3 + Flask 架构，提供视频上传、参数配置、实时视频流和事件推送，适合演示和监控

<p>
<img width="533" height="303" alt="系统界面1" src="https://github.com/user-attachments/assets/e518e495-e5f7-41ae-8b9a-f09f19aa2822" />
</p>

## 快速开始

```bash
# 1. 创建虚拟环境
python -m venv venv
source venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 确保模型文件存在: models/yolov5s.pt, models/ckpt.t7

# 4. 运行
python application/main/app_track.py --source videos/test.mp4 --show
```

## 检测功能

| 功能 | 说明 |
|------|------|
| 车辆检测 | YOLOv5 检测 bicycle/car/motorcycle/bus/truck |
| 目标跟踪 | DeepSORT 多目标跟踪（Kalman 滤波 + ReID 特征匹配） |
| 停车检测 | 连续 N 帧位移低于阈值 → PARKED |
| 低速/拥堵检测 | 平均速度低于阈值 → SLOW；多车低速 → CONGESTION |
| 逆行检测 | 运动方向与设定方向相反 → WRONG WAY（需手动启用） |
| 区域入侵检测 | 车辆中心进入指定 ROI → INTRUSION（需手动启用） |
| 性能报告 | 检测结束后输出 FPS、推理时间、CPU/内存占用 |

## 命令行参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--source` | str | **必填** | 输入视频文件路径（mp4/avi） |
| `--output` | str | 自动 | 输出视频保存目录 |
| `--show` | flag | False | 实时显示检测跟踪画面 |
| `--upper-ratio` | float | 0.4 | 顶部 UNUSED 区域比例（0~1） |
| `--lower-ratio` | float | 0.9231 | 底部 UNUSED 区域比例（0~1） |
| `--parking-displacement` | float | 5.0 | 停车判定位移阈值（像素） |
| `--parking-frames` | int | 30 | 停车判定连续帧数阈值 |
| `--speed-threshold` | float | 3.0 | 低速判定阈值（像素/帧） |
| `--congestion-count` | int | 3 | 拥堵判定最低车辆数 |
| `--congestion-history` | int | 10 | 平均速度计算历史帧数 |
| `--wrong-way-direction` | str | None | 启用逆行检测，正常方向（left/right/up/down） |
| `--wrong-way-frames` | int | 5 | 逆行判定连续帧数阈值 |
| `--wrong-way-displacement` | float | 2.0 | 逆行判定最小位移（像素） |
| `--roi` | str | None | 启用入侵检测，顶点格式 "x1,y1;x2,y2;..." |

## 使用示例

```bash
# 基础运行
python application/main/app_track.py --source videos/test.mp4 --show

# 调整检测区域（去除画面上下无关部分）
python application/main/app_track.py --source videos/test.mp4 --show \
    --upper-ratio 0.2 --lower-ratio 0.85

# 启用逆行检测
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

## Web 端

Web 系统由 Flask 后端和 Vue 3 前端组成，通过浏览器完成视频上传、参数配置、实时检测和结果查看。

### 启动后端

```bash
# 确保已激活虚拟环境并安装依赖
source venv/bin/activate
pip install -r requirements.txt

# 启动 Flask 服务（端口 8000）
python -m web.app
```

### 启动前端

```bash
cd web/frontend

# 安装前端依赖（仅首次）
npm install

# 开发模式启动（端口 3000，自动代理 API 到 8000）
npm run dev
```

浏览器访问 `http://localhost:3000` 即可使用。

### 生产部署

```bash
cd web/frontend
npm run build        # 构建到 frontend/dist

# 构建后 Flask 直接提供静态文件，只需启动后端
python -m web.app    # 访问 http://localhost:8000
```

### Web API 概览

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/upload` | POST | 上传检测视频 |
| `/api/videos` | GET | 获取已上传视频列表 |
| `/api/detection/params` | GET | 获取检测参数定义 |
| `/api/detection/models` | GET | 获取可用模型列表 |
| `/api/detection/start` | POST | 启动检测任务 |
| `/api/detection/stop` | POST | 停止检测任务 |
| `/api/detection/status` | GET | 获取检测运行状态 |
| `/api/detection/stats` | GET | 获取实时统计数据 |
| `/api/detection/report` | GET | 获取检测完成后的性能报告 |
| `/api/detection/output-video` | GET | 下载检测结果视频 |
| `/api/stream/video` | GET | MJPEG 实时视频流 |
| `/api/stream/events` | GET | SSE 实时事件推送 |

## 可视化效果

### 事件标注

| 事件 | 标签 | 边框颜色 |
|------|------|----------|
| 逆行 | WRONG WAY | 紫色 |
| 入侵 | INTRUSION | 橙色 |
| 停车 | PARKED | 红色 |
| 低速 | SLOW | 蓝色 |

### 画面叠加

- 顶部/底部灰色半透明 UNUSED ZONE
- ROI 区域黄色半透明填充 + 边框
- 画面左上角事件统计（拥堵/逆行/入侵）
- 每辆车标注 `类别-id N [状态]`

## 性能报告

检测结束后自动输出：

```
=======================================================
              Performance Report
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
.
├── models/                              # 模型权重
│   ├── yolov5s.pt                       # YOLOv5 检测模型
│   └── ckpt.t7                          # DeepSORT ReID 模型
├── settings/
│   └── deep_sort.yaml                   # DeepSORT 配置
├── videos/                              # 测试视频
├── application/main/
│   ├── app_track.py                     # 主入口
│   ├── infrastructure/
│   │   ├── handlers/
│   │   │   └── track.py                 # 核心跟踪逻辑
│   │   ├── detectors/
│   │   │   ├── parking_detector.py      # 停车检测器
│   │   │   ├── congestion_detector.py   # 低速/拥堵检测器
│   │   │   ├── wrong_way_detector.py    # 逆行检测器
│   │   │   └── intrusion_detector.py    # 区域入侵检测器
│   │   ├── helper/
│   │   │   └── zone_drawer_helper.py    # 区域绘制工具
│   │   ├── yolov5/                      # YOLOv5 推理
│   │   └── deep_sort_pytorch/           # DeepSORT 跟踪
│   ├── inference/output/                # 输出视频
│   └── util/
│       └── common.py                    # 通用工具函数
├── web/                                  # Web 系统
│   ├── app.py                            # Flask 主入口
│   ├── detection_service.py              # 检测服务层
│   ├── api/
│   │   ├── upload.py                     # 视频上传 API
│   │   ├── detection.py                  # 检测控制 API
│   │   └── stream.py                     # 视频流 / SSE API
│   └── frontend/                         # Vue 3 前端
│       ├── src/
│       │   ├── views/
│       │   │   └── Dashboard.vue         # 主仪表盘
│       │   └── components/
│       │       ├── VideoPlayer.vue       # 视频播放器
│       │       ├── ConfigPanel.vue       # 参数配置面板
│       │       ├── EventPanel.vue        # 实时事件列表
│       │       ├── StatsPanel.vue        # 实时统计面板
│       │       └── ChartPanel.vue        # ECharts 图表
│       ├── package.json
│       └── vite.config.js
├── run_track.sh                         # CLI 便捷脚本
├── run_web.sh                           # Web 后端便捷脚本
├── requirements.txt
└── README.md
```

## 技术架构

```
Web 前端 (Vue 3) ←→ Flask API ←→ DetectionService ←→ Tracker
                                           │
                                           ├─ YOLOv5 检测 → NMS → [x,y,w,h,conf,class]
                                           ├─ DeepSORT 跟踪 → Kalman 滤波 + ReID 特征匹配
                                           └─ 事件检测
                                               ├─ 停车检测
                                               ├─ 低速 / 拥堵检测
                                               ├─ 逆行检测（可选）
                                               └─ 区域入侵检测（可选）
```

## 检测类别

| ID | 类别 |
|----|------|
| 1  | bicycle（自行车） |
| 2  | car（汽车） |
| 3  | motorcycle（摩托车） |
| 5  | bus（公交车） |
| 7  | truck（卡车） |
