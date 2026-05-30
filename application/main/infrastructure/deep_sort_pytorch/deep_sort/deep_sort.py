import numpy as np
import torch

from .deep.feature_extractor import Extractor
from .sort.nn_matching import NearestNeighborDistanceMetric
from .sort.detection import Detection
from .sort.tracker import Tracker


__all__ = ['DeepSort']


class DeepSort(object):
    def __init__(self, model_path, max_dist=0.2, min_confidence=0.3, max_iou_distance=0.7, max_age=70, n_init=3, nn_budget=100, use_cuda=True):
        self.min_confidence = min_confidence

        self.extractor = Extractor(model_path, use_cuda=use_cuda)

        max_cosine_distance = max_dist
        metric = NearestNeighborDistanceMetric(
            "cosine", max_cosine_distance, nn_budget)
        self.tracker = Tracker(
            metric, max_iou_distance=max_iou_distance, max_age=max_age, n_init=n_init)

    def update(self, bbox_xywh, confidences, classes, ori_img, use_yolo_preds=False):
        self.height, self.width = ori_img.shape[:2]
        # generate detections
        features = self._get_features(bbox_xywh, ori_img)
        bbox_tlwh = self._xywh_to_tlwh(bbox_xywh)
        detections = [Detection(bbox_tlwh[i], conf, features[i]) for i, conf in enumerate(
            confidences) if conf > self.min_confidence]

        # run on non-maximum supression
        boxes = np.array([d.tlwh for d in detections])
        scores = np.array([d.confidence for d in detections])

        # update tracker
        self.tracker.predict()
        self.tracker.update(detections, classes)

        # output bbox identities
        outputs = []
        for track in self.tracker.tracks:
            if not track.is_confirmed() or track.time_since_update > 1:
                continue
            if use_yolo_preds:
                det = track.get_yolo_pred()
                x1, y1, x2, y2 = self._tlwh_to_xyxy(det.tlwh)
            else:
                box = track.to_tlwh()
                x1, y1, x2, y2 = self._tlwh_to_xyxy(box)
            track_id = track.track_id
            class_id = track.class_id
            outputs.append(np.array([x1, y1, x2, y2, track_id, class_id], dtype=np.int64))
        if len(outputs) > 0:
            outputs = np.stack(outputs, axis=0)
        return outputs

    """
    TODO:
        Convert bbox from xc_yc_w_h to xtl_ytl_w_h
    Thanks JieChen91@github.com for reporting this bug!
    """
    @staticmethod
    def _xywh_to_tlwh(bbox_xywh):
        if isinstance(bbox_xywh, np.ndarray):
            bbox_tlwh = bbox_xywh.copy()
        elif isinstance(bbox_xywh, torch.Tensor):
            bbox_tlwh = bbox_xywh.clone()
        bbox_tlwh[:, 0] = bbox_xywh[:, 0] - bbox_xywh[:, 2] / 2.
        bbox_tlwh[:, 1] = bbox_xywh[:, 1] - bbox_xywh[:, 3] / 2.
        return bbox_tlwh

    def _xywh_to_xyxy(self, bbox_xywh):
        x, y, w, h = bbox_xywh
        x1 = max(int(x - w / 2), 0)
        x2 = min(int(x + w / 2), self.width - 1)
        y1 = max(int(y - h / 2), 0)
        y2 = min(int(y + h / 2), self.height - 1)
        return x1, y1, x2, y2

    def _tlwh_to_xyxy(self, bbox_tlwh):
        """
        TODO:
            Convert bbox from xtl_ytl_w_h to xc_yc_w_h
        Thanks JieChen91@github.com for reporting this bug!
        """
        x, y, w, h = bbox_tlwh
        x1 = max(int(x), 0)
        x2 = min(int(x+w), self.width - 1)
        y1 = max(int(y), 0)
        y2 = min(int(y+h), self.height - 1)
        return x1, y1, x2, y2

    def predict_only(self, ori_img):
        """仅执行 Kalman 滤波器预测，不使用新检测更新跟踪器。

        用于降频跳帧场景：跳过 YOLO 推理时，仅推进 Kalman 预测位置，
        不干涉轨迹生命周期（不调 mark_missed），保证：
        - Tentative 轨迹不会因跳帧被立即删除
        - Confirmed 轨迹不会因 time_since_update 累积超过 max_age 被误删
        轨迹的增删管理留给下一次 YOLO 帧的 update() 处理。

        与 update() 一致，仅返回 Confirmed 轨迹，过滤 Tentative 轨迹。

        Args:
            ori_img: 当前帧图像（用于获取画面尺寸）

        Returns:
            ndarray of shape (N, 6): [x1, y1, x2, y2, track_id, class_id]
            无活跃轨迹时返回空列表 []
        """
        self.height, self.width = ori_img.shape[:2]

        # 保存 age / time_since_update，跳帧不应影响轨迹生命周期
        saved_state = {}
        for track in self.tracker.tracks:
            saved_state[track.track_id] = (track.age, track.time_since_update)

        # 推进 Kalman 滤波器，获取预测位置（会递增 age 和 time_since_update）
        self.tracker.predict()

        # 恢复 age / time_since_update：跳帧不应累积 time_since_update，
        # 否则下次 YOLO 帧的级联匹配会因 time_since_update 过大而无法匹配已有轨迹，
        # 导致同一车辆被反复分配新 ID
        for track in self.tracker.tracks:
            if track.track_id in saved_state:
                track.age, track.time_since_update = saved_state[track.track_id]

        # 构建输出：仅返回 Confirmed 轨迹的 Kalman 预测位置（与 update() 一致），
        # 过滤 Tentative 轨迹避免在跳帧画面中出现未确认的"意外框"
        outputs = []
        for track in self.tracker.tracks:
            if track.is_deleted() or not track.is_confirmed():
                continue
            box = track.to_tlwh()
            x1, y1, x2, y2 = self._tlwh_to_xyxy(box)
            track_id = track.track_id
            class_id = track.class_id
            outputs.append(np.array([x1, y1, x2, y2, track_id, class_id], dtype=np.int64))
        if len(outputs) > 0:
            outputs = np.stack(outputs, axis=0)
        return outputs

    def increment_ages(self):
        self.tracker.increment_ages()

    def _xyxy_to_tlwh(self, bbox_xyxy):
        x1, y1, x2, y2 = bbox_xyxy

        t = x1
        l = y1
        w = int(x2 - x1)
        h = int(y2 - y1)
        return t, l, w, h

    def _get_features(self, bbox_xywh, ori_img):
        im_crops = []
        for box in bbox_xywh:
            x1, y1, x2, y2 = self._xywh_to_xyxy(box)
            im = ori_img[y1:y2, x1:x2]
            im_crops.append(im)
        if im_crops:
            features = self.extractor(im_crops)
        else:
            features = np.array([])
        return features
