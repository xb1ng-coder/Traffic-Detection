"""
降频采样辅助模块

通过跳帧方式降低 YOLO 推理频率，在保持视频时长不变的前提下减少计算量。
跳过的帧不执行 YOLO 推理，而是使用 DeepSORT 的 Kalman 滤波器预测位置
来维持跟踪连续性和事件检测。

用法:
    sampler = FrameSampler(skip_frames=2)   # 每隔 2 帧做 1 次 YOLO 推理
    if sampler.should_process(frame_idx):
        # 执行 YOLO 推理...
        sampler.update_detections(xywhs, confs, clss)  # 保存检测结果(用于统计)
    else:
        # 跳过 YOLO 推理，使用 deepsort.predict_only() 获取预测位置
        # 仍需用预测位置更新事件检测器
"""


class FrameSampler:
    def __init__(self, skip_frames=0):
        """
        Args:
            skip_frames: 跳帧数，0=每帧都处理(默认)，N=跳过 N 帧后处理 1 帧
                         例如: skip_frames=1 → 每 2 帧做 1 次 YOLO 推理 (50% 降频)
                               skip_frames=2 → 每 3 帧做 1 次 YOLO 推理 (67% 降频)
        """
        self.skip_frames = skip_frames
        # 上一帧的 YOLO 检测结果（区域过滤后），供跳帧时复用
        self._last_xywhs = None
        self._last_confs = None
        self._last_clss = None
        self.total_frames = 0             # 总帧数
        self.processed_frames = 0         # 实际执行 YOLO 推理的帧数
        self.skipped_frames = 0           # 跳过 YOLO 推理的帧数

    @property
    def enabled(self):
        """降频是否启用"""
        return self.skip_frames > 0

    @property
    def has_last_detections(self):
        """是否有上一帧的检测结果可供复用"""
        return self._last_xywhs is not None

    def should_process(self, frame_idx):
        """
        判断当前帧是否需要执行 YOLO 推理

        Args:
            frame_idx: 当前帧索引 (从 0 开始)

        Returns:
            True = 需要推理, False = 跳过推理复用上一帧检测结果
        """
        self.total_frames += 1
        if not self.enabled:
            self.processed_frames += 1
            return True
        # 每 (skip_frames + 1) 帧执行 1 次 YOLO 推理
        if frame_idx % (self.skip_frames + 1) == 0:
            self.processed_frames += 1
            return True
        self.skipped_frames += 1
        return False

    def update_detections(self, xywhs, confs, clss):
        """
        保存最新一次 YOLO 推理的检测结果（区域过滤后），供跳帧时复用

        Args:
            xywhs: 检测框 [x_center, y_center, w, h]，torch.Tensor 或 np.ndarray
            confs: 置信度，torch.Tensor 或 np.ndarray
            clss:  类别 ID，torch.Tensor 或 np.ndarray
        """
        import numpy as np
        self._last_xywhs = np.array(xywhs) if not isinstance(xywhs, np.ndarray) else xywhs.copy()
        self._last_confs = np.array(confs) if not isinstance(confs, np.ndarray) else confs.copy()
        self._last_clss = np.array(clss) if not isinstance(clss, np.ndarray) else clss.copy()

    def get_last_detections(self):
        """
        获取上一帧的检测结果（区域过滤后）

        Returns:
            (xywhs, confs, clss) 元组，均为 np.ndarray；
            如果没有缓存则返回 (None, None, None)
        """
        if not self.has_last_detections:
            return None, None, None
        return self._last_xywhs, self._last_confs, self._last_clss

    def get_summary(self):
        """获取降频统计摘要"""
        skip_rate = self.skipped_frames / self.total_frames * 100 if self.total_frames > 0 else 0
        effective_fps_ratio = self.processed_frames / self.total_frames if self.total_frames > 0 else 1.0
        return {
            'total_frames': self.total_frames,
            'processed_frames': self.processed_frames,
            'skipped_frames': self.skipped_frames,
            'skip_rate': skip_rate,
            'effective_fps_ratio': effective_fps_ratio,
        }
