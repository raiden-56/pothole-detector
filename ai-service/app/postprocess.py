"""Pre/post-processing for YOLOv8 / YOLO11 style detection heads (pure NumPy + OpenCV).

ONNX output layout: (1, 4 + num_classes, num_anchors) with rows [cx, cy, w, h, class scores…]
in letterboxed input-pixel coordinates; scores are already sigmoid-activated.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Detection:
    label: str
    class_id: int
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in original image pixels

    def area(self) -> float:
        return max(0.0, self.box[2] - self.box[0]) * max(0.0, self.box[3] - self.box[1])


@dataclass
class LetterboxInfo:
    ratio: float
    pad_w: float
    pad_h: float
    orig_w: int
    orig_h: int


def letterbox(img: np.ndarray, size: int, color: int = 114) -> tuple[np.ndarray, LetterboxInfo]:
    h, w = img.shape[:2]
    r = min(size / h, size / w)
    new_w, new_h = int(round(w * r)), int(round(h * r))
    resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR) if (new_w, new_h) != (w, h) else img
    pad_w, pad_h = (size - new_w) / 2, (size - new_h) / 2
    top, bottom = int(round(pad_h - 0.1)), int(round(pad_h + 0.1))
    left, right = int(round(pad_w - 0.1)), int(round(pad_w + 0.1))
    out = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(color, color, color))
    out = out[:size, :size]
    return out, LetterboxInfo(r, left, top, w, h)


def to_tensor(img_bgr: np.ndarray, dtype=np.float32) -> np.ndarray:
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    return np.ascontiguousarray(rgb.transpose(2, 0, 1)[None].astype(dtype) / 255.0)


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU between boxes a (N,4) and b (M,4) in xyxy."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)), dtype=np.float32)
    tl = np.maximum(a[:, None, :2], b[None, :, :2])
    br = np.minimum(a[:, None, 2:], b[None, :, 2:])
    inter = np.prod(np.clip(br - tl, 0, None), axis=2)
    area_a = np.prod(a[:, 2:] - a[:, :2], axis=1)
    area_b = np.prod(b[:, 2:] - b[:, :2], axis=1)
    return inter / np.maximum(area_a[:, None] + area_b[None, :] - inter, 1e-9)


def nms(boxes: np.ndarray, scores: np.ndarray, iou_thres: float) -> np.ndarray:
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]
        keep.append(i)
        if order.size == 1:
            break
        ious = iou_matrix(boxes[i:i + 1], boxes[order[1:]])[0]
        order = order[1:][ious <= iou_thres]
    return np.array(keep, dtype=np.int64)


def decode_yolo(output: np.ndarray, num_classes: int, conf_thres: float, iou_thres: float,
                max_det: int = 300) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Returns (boxes xyxy (K,4) in letterbox coords, scores (K,), class ids (K,))."""
    pred = np.asarray(output)
    if pred.ndim == 3:
        pred = pred[0]
    if pred.shape[0] != 4 + num_classes and pred.shape[1] == 4 + num_classes:
        pred = pred.T
    if pred.shape[0] != 4 + num_classes:
        raise ValueError(f"Unexpected YOLO output shape {output.shape} for {num_classes} classes")
    xywh = pred[:4].T
    cls_scores = pred[4:].T
    cls = cls_scores.argmax(axis=1)
    conf = cls_scores[np.arange(len(cls)), cls]
    mask = conf >= conf_thres
    if not mask.any():
        empty = np.zeros((0,), dtype=np.float32)
        return np.zeros((0, 4), dtype=np.float32), empty, empty.astype(np.int64)
    xywh, conf, cls = xywh[mask], conf[mask], cls[mask]
    boxes = np.empty_like(xywh)
    boxes[:, 0] = xywh[:, 0] - xywh[:, 2] / 2
    boxes[:, 1] = xywh[:, 1] - xywh[:, 3] / 2
    boxes[:, 2] = xywh[:, 0] + xywh[:, 2] / 2
    boxes[:, 3] = xywh[:, 1] + xywh[:, 3] / 2
    # class-aware NMS via coordinate offset trick
    offset = cls[:, None].astype(np.float32) * 10_000.0
    keep = nms(boxes + offset, conf, iou_thres)[:max_det]
    return boxes[keep], conf[keep], cls[keep]


def scale_boxes(boxes: np.ndarray, info: LetterboxInfo) -> np.ndarray:
    out = boxes.copy()
    out[:, [0, 2]] = (out[:, [0, 2]] - info.pad_w) / info.ratio
    out[:, [1, 3]] = (out[:, [1, 3]] - info.pad_h) / info.ratio
    out[:, [0, 2]] = out[:, [0, 2]].clip(0, info.orig_w)
    out[:, [1, 3]] = out[:, [1, 3]].clip(0, info.orig_h)
    return out
