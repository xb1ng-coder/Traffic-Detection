"""
逆行检测器

通过跟踪每个目标的运动方向，判断是否发生逆行事件。
设定正常行驶方向（如 →），当车辆运动方向与正常方向相反时判定为逆行。
支持 4 个基本方向: right(→), left(←), down(↓), up(↑)
"""

import numpy as np
from collections import defaultdict


# 方向定义：名称 → (dx_sign, dy_sign)，0 表示忽略该分量
DIRECTION_MAP = {
    'right': (1, 0),    # 正常方向 →（dx > 0）
    'left':  (-1, 0),   # 正常方向 ←（dx < 0）
    'down':  (0, 1),    # 正常方向 ↓（dy > 0）
    'up':    (0, -1),   # 正常方向 ↑（dy < 0）
}


class WrongWayDetector:
    def __init__(self, normal_direction='right', min_frames=5, min_displacement=2.0):
        """
        Args:
            normal_direction: 正常行驶方向，支持 'right', 'left', 'down', 'up'（默认 'right' 即 →）
            min_frames: 连续逆行帧数阈值，超过此值判定为逆行（默认 5）
            min_displacement: 最小位移阈值（像素），每帧位移需超过此值才计入方向判断（默认 2.0）
        """
        if normal_direction not in DIRECTION_MAP:
            raise ValueError(f"不支持的方向: {normal_direction}，可选: {list(DIRECTION_MAP.keys())}")
        self.normal_direction = normal_direction
        self.dx_sign, self.dy_sign = DIRECTION_MAP[normal_direction]
        self.min_frames = min_frames
        self.min_displacement = min_displacement

        # track_id -> 上一帧中心点坐标 (cx, cy)
        self.prev_positions = {}
        # track_id -> 连续逆行帧数
        self.wrong_way_frames = defaultdict(int)
        # track_id -> 是否已标记为逆行
        self.is_wrong_way = {}

    def update(self, track_id, bbox):
        """
        每帧调用，传入目标 ID 和边界框，返回是否为逆行。

        Args:
            track_id: 目标追踪 ID
            bbox: [x1, y1, x2, y2] 边界框坐标

        Returns:
            bool: True 表示该目标当前处于逆行状态
        """
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0

        if track_id in self.prev_positions:
            prev_cx, prev_cy = self.prev_positions[track_id]
            dx = cx - prev_cx
            dy = cy - prev_cy
            displacement = np.sqrt(dx ** 2 + dy ** 2)

            if displacement >= self.min_displacement:
                # 判断运动方向是否与正常方向相反
                is_opposite = False
                if self.dx_sign != 0:
                    # 水平方向：正常 dx_sign>0 需要 dx>0，反向则 dx<0
                    if dx * self.dx_sign < 0:
                        is_opposite = True
                if self.dy_sign != 0:
                    # 垂直方向
                    if dy * self.dy_sign < 0:
                        is_opposite = True

                if is_opposite:
                    self.wrong_way_frames[track_id] += 1
                else:
                    self.wrong_way_frames[track_id] = 0
                    self.is_wrong_way[track_id] = False
            # 位移太小，不改变方向计数（可能是静止或噪声）
        else:
            self.wrong_way_frames[track_id] = 0
            self.is_wrong_way[track_id] = False

        self.prev_positions[track_id] = (cx, cy)

        # 判断是否达到逆行条件
        if self.wrong_way_frames[track_id] >= self.min_frames:
            self.is_wrong_way[track_id] = True

        return self.is_wrong_way[track_id]

    def get_wrong_way_ids(self):
        """返回当前所有逆行目标的 ID 列表"""
        return [tid for tid, ww in self.is_wrong_way.items() if ww]

    def remove(self, track_id):
        """移除已消失的目标，释放内存"""
        self.prev_positions.pop(track_id, None)
        self.wrong_way_frames.pop(track_id, None)
        self.is_wrong_way.pop(track_id, None)

    def reset(self):
        """重置所有状态"""
        self.prev_positions.clear()
        self.wrong_way_frames.clear()
        self.is_wrong_way.clear()
