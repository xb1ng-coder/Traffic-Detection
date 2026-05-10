"""
停车检测器

通过跟踪每个目标在连续帧中的位移，判断是否发生停车事件。
当某个目标连续 N 帧的位移均小于阈值时，判定为停车。
"""

import numpy as np
from collections import defaultdict


class ParkingDetector:
    def __init__(self, min_displacement=5.0, consecutive_frames=30):
        """
        Args:
            min_displacement: 最小位移阈值（像素），低于此值视为"未移动"（默认 5.0）
            consecutive_frames: 连续未移动帧数阈值，超过此值判定为停车（默认 30）
        """
        self.min_displacement = min_displacement
        self.consecutive_frames = consecutive_frames

        # track_id -> 上一帧中心点坐标 (cx, cy)
        self.prev_positions = {}
        # track_id -> 连续未移动的帧数
        self.static_frames = defaultdict(int)
        # track_id -> 是否已标记为停车
        self.is_parked = {}

    def update(self, track_id, bbox):
        """
        每帧调用，传入目标 ID 和边界框，返回是否为停车状态。

        Args:
            track_id: 目标追踪 ID
            bbox: [x1, y1, x2, y2] 边界框坐标

        Returns:
            bool: True 表示该目标当前处于停车状态
        """
        # 计算当前帧中心点
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0

        if track_id in self.prev_positions:
            prev_cx, prev_cy = self.prev_positions[track_id]
            displacement = np.sqrt((cx - prev_cx) ** 2 + (cy - prev_cy) ** 2)

            if displacement < self.min_displacement:
                self.static_frames[track_id] += 1
            else:
                self.static_frames[track_id] = 0
                self.is_parked[track_id] = False
        else:
            # 首次出现，初始化
            self.static_frames[track_id] = 0
            self.is_parked[track_id] = False

        # 更新位置
        self.prev_positions[track_id] = (cx, cy)

        # 判断是否达到停车条件
        if self.static_frames[track_id] >= self.consecutive_frames:
            self.is_parked[track_id] = True

        return self.is_parked[track_id]

    def get_parked_ids(self):
        """返回当前所有停车目标的 ID 列表"""
        return [tid for tid, parked in self.is_parked.items() if parked]

    def remove(self, track_id):
        """移除已消失的目标，释放内存"""
        self.prev_positions.pop(track_id, None)
        self.static_frames.pop(track_id, None)
        self.is_parked.pop(track_id, None)

    def reset(self):
        """重置所有状态"""
        self.prev_positions.clear()
        self.static_frames.clear()
        self.is_parked.clear()
