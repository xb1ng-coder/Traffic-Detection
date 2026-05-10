"""
区域入侵/越界检测器

通过设定 ROI（Region of Interest）多边形区域，检测车辆是否进入该区域。
当车辆中心点位于 ROI 多边形内部时，判定为区域入侵。
默认不启用，通过 --roi 参数指定多边形顶点后启用。
"""

import numpy as np
import cv2


class IntrusionDetector:
    def __init__(self, roi_points):
        """
        Args:
            roi_points: ROI 多边形顶点列表，格式为 [(x1,y1), (x2,y2), ...]
                        至少需要 3 个顶点构成多边形
        """
        if roi_points is None or len(roi_points) < 3:
            raise ValueError("ROI 区域至少需要 3 个顶点")
        self.roi_points = np.array(roi_points, dtype=np.int32)

        # track_id -> 是否在区域内
        self.is_intruding = {}
        # 当前入侵车辆数
        self.intrusion_count = 0

    def update(self, track_id, bbox):
        """
        每帧调用，传入目标 ID 和边界框，返回该目标是否在 ROI 区域内。

        Args:
            track_id: 目标追踪 ID
            bbox: [x1, y1, x2, y2] 边界框坐标

        Returns:
            bool: True 表示该目标当前处于 ROI 区域内
        """
        cx = int((bbox[0] + bbox[2]) / 2.0)
        cy = int((bbox[1] + bbox[3]) / 2.0)

        # 使用 cv2.pointPolygonTest 判断点是否在多边形内
        # 返回值 > 0 表示在内部，= 0 表示在边上，< 0 表示在外部
        result = cv2.pointPolygonTest(self.roi_points, (cx, cy), False)
        self.is_intruding[track_id] = result >= 0
        return self.is_intruding[track_id]

    def check_intrusion(self):
        """
        在所有目标 update 完成后调用，统计入侵车辆数。

        Returns:
            int: 当前在 ROI 区域内的车辆数
        """
        self.intrusion_count = sum(1 for v in self.is_intruding.values() if v)
        return self.intrusion_count

    def get_intruding_ids(self):
        """返回当前所有入侵目标的 ID 列表"""
        return [tid for tid, intruding in self.is_intruding.items() if intruding]

    def draw_roi(self, im0, color=(0, 255, 255), thickness=2, fill_alpha=0.2):
        """
        在画面上绘制 ROI 区域。

        Args:
            im0: 当前帧图像
            color: ROI 边框颜色 (B, G, R)（默认黄色）
            thickness: 边框线宽
            fill_alpha: 填充透明度 (0~1)
        """
        # 绘制半透明填充
        overlay = im0.copy()
        cv2.fillPoly(overlay, [self.roi_points], color)
        cv2.addWeighted(overlay, fill_alpha, im0, 1 - fill_alpha, 0, im0)
        # 绘制边框
        cv2.polylines(im0, [self.roi_points], isClosed=True, color=color, thickness=thickness)
        # 标注 "ROI"
        M = cv2.moments(self.roi_points)
        if M["m00"] > 0:
            cx = int(M["m10"] / M["m00"])
            cy = int(M["m01"] / M["m00"])
            cv2.putText(im0, "ROI", (cx - 20, cy),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    def remove(self, track_id):
        """移除已消失的目标，释放内存"""
        self.is_intruding.pop(track_id, None)

    def reset(self):
        """重置所有状态"""
        self.is_intruding.clear()
        self.intrusion_count = 0


def parse_roi_string(roi_str):
    """
    解析命令行传入的 ROI 字符串为顶点列表。

    格式: "x1,y1;x2,y2;x3,y3;..."
    示例: "100,200;500,200;500,600;100,600"

    Args:
        roi_str: ROI 字符串

    Returns:
        list of tuples: [(x1,y1), (x2,y2), ...] 或 None（如果输入为空）
    """
    if not roi_str:
        return None
    points = []
    for pair in roi_str.split(';'):
        parts = pair.strip().split(',')
        if len(parts) != 2:
            raise ValueError(f"无效的坐标点: '{pair}'，格式应为 'x,y'")
        points.append((int(parts[0].strip()), int(parts[1].strip())))
    if len(points) < 3:
        raise ValueError(f"ROI 区域至少需要 3 个顶点，当前只有 {len(points)} 个")
    return points
