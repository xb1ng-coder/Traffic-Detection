"""
拥堵检测器

通过跟踪每个目标的平均速度判断低速状态，当多个车辆同时低速时判定为拥堵。
- 平均速度 < 低速阈值 → 低速
- 低速车辆数 >= 拥堵车辆数阈值 → 拥堵
"""

import numpy as np
from collections import defaultdict


class CongestionDetector:
    def __init__(self, speed_threshold=3.0, congestion_count=3, history_length=10):
        """
        Args:
            speed_threshold: 低速阈值（像素/帧），平均速度低于此值视为低速（默认 3.0）
            congestion_count: 拥堵车辆数阈值，低速车辆数 >= 此值判定为拥堵（默认 3）
            history_length: 计算平均速度的历史帧数（默认 10）
        """
        self.speed_threshold = speed_threshold
        self.congestion_count = congestion_count
        self.history_length = history_length

        # track_id -> 上一帧中心点坐标 (cx, cy)
        self.prev_positions = {}
        # track_id -> 近期速度列表（用于计算平均速度）
        self.speed_history = defaultdict(list)
        # track_id -> 是否为低速
        self.is_slow = {}
        # 当前是否处于拥堵状态
        self.is_congested = False
        # 当前低速车辆数
        self.slow_count = 0

    def update(self, track_id, bbox):
        """
        每帧调用，传入目标 ID 和边界框，返回该目标是否为低速。

        Args:
            track_id: 目标追踪 ID
            bbox: [x1, y1, x2, y2] 边界框坐标

        Returns:
            bool: True 表示该目标当前处于低速状态
        """
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0

        if track_id in self.prev_positions:
            prev_cx, prev_cy = self.prev_positions[track_id]
            speed = np.sqrt((cx - prev_cx) ** 2 + (cy - prev_cy) ** 2)
            self.speed_history[track_id].append(speed)
            # 只保留最近 history_length 帧的速度
            if len(self.speed_history[track_id]) > self.history_length:
                self.speed_history[track_id].pop(0)
            avg_speed = np.mean(self.speed_history[track_id])
            self.is_slow[track_id] = avg_speed < self.speed_threshold
        else:
            self.speed_history[track_id] = []
            self.is_slow[track_id] = False

        self.prev_positions[track_id] = (cx, cy)
        return self.is_slow[track_id]

    def check_congestion(self):
        """
        在所有目标 update 完成后调用，判断是否发生拥堵。

        Returns:
            bool: True 表示当前处于拥堵状态
        """
        self.slow_count = sum(1 for v in self.is_slow.values() if v)
        self.is_congested = self.slow_count >= self.congestion_count
        return self.is_congested

    def get_slow_ids(self):
        """返回当前所有低速目标的 ID 列表"""
        return [tid for tid, slow in self.is_slow.items() if slow]

    def get_status_text(self):
        """返回当前拥堵状态文本，用于画面显示"""
        if self.is_congested:
            return f"CONGESTION ({self.slow_count} slow)"
        elif self.slow_count > 0:
            return f"LOW SPEED x{self.slow_count}"
        return ""

    def remove(self, track_id):
        """移除已消失的目标，释放内存"""
        self.prev_positions.pop(track_id, None)
        self.speed_history.pop(track_id, None)
        self.is_slow.pop(track_id, None)

    def reset(self):
        """重置所有状态"""
        self.prev_positions.clear()
        self.speed_history.clear()
        self.is_slow.clear()
        self.is_congested = False
        self.slow_count = 0
