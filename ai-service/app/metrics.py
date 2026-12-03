"""Detection metrics (precision, recall, AP@0.5, AP@0.5:0.95) — 101-point interpolated AP as in COCO.

Used by training/evaluate_onnx.py and the model-evaluation tests so that the *deployed* ONNX
inference path (letterbox → decode → NMS) is what gets measured.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.postprocess import iou_matrix

IOU_THRESHOLDS = np.linspace(0.5, 0.95, 10)


@dataclass
class ImageResult:
    gt_boxes: np.ndarray  # (G, 4) xyxy
    gt_classes: np.ndarray  # (G,)
    pred_boxes: np.ndarray  # (P, 4)
    pred_scores: np.ndarray  # (P,)
    pred_classes: np.ndarray  # (P,)


def _ap(recall: np.ndarray, precision: np.ndarray) -> float:
    """COCO 101-point AP: mean over r∈{0,.01,…,1} of max precision at recall ≥ r (0 if unreachable)."""
    if len(recall) == 0:
        return 0.0
    envelope = np.maximum.accumulate(precision[::-1])[::-1]
    idx = np.searchsorted(recall, np.linspace(0, 1, 101), side="left")
    q = np.where(idx < len(envelope), envelope[np.minimum(idx, len(envelope) - 1)], 0.0)
    return float(q.mean())


def _match(res: ImageResult) -> np.ndarray:
    """(P, T) boolean: prediction is a true positive at each IoU threshold."""
    tp = np.zeros((len(res.pred_boxes), len(IOU_THRESHOLDS)), dtype=bool)
    if len(res.pred_boxes) == 0 or len(res.gt_boxes) == 0:
        return tp
    ious = iou_matrix(res.pred_boxes.astype(np.float32), res.gt_boxes.astype(np.float32))
    same = res.pred_classes[:, None] == res.gt_classes[None, :]
    order = np.argsort(-res.pred_scores)
    for ti, thr in enumerate(IOU_THRESHOLDS):
        taken = np.zeros(len(res.gt_boxes), dtype=bool)
        for p in order:
            cand = np.where(same[p] & (ious[p] >= thr) & ~taken)[0]
            if cand.size:
                g = cand[np.argmax(ious[p, cand])]
                taken[g] = True
                tp[p, ti] = True
    return tp


def evaluate(results: list[ImageResult], num_classes: int, class_names: list[str] | None = None,
             conf_for_pr: float = 0.25) -> dict:
    tps, scores, classes = [], [], []
    n_gt = np.zeros(num_classes, dtype=int)
    for r in results:
        tps.append(_match(r))
        scores.append(r.pred_scores)
        classes.append(r.pred_classes)
        for c in r.gt_classes:
            n_gt[int(c)] += 1
    tp = np.concatenate(tps) if tps else np.zeros((0, len(IOU_THRESHOLDS)), dtype=bool)
    sc = np.concatenate(scores) if scores else np.zeros(0)
    cl = np.concatenate(classes) if classes else np.zeros(0)

    per_class = {}
    ap50s, ap5095s, precs, recs = [], [], [], []
    for c in range(num_classes):
        name = class_names[c] if class_names else str(c)
        mask = cl == c
        if n_gt[c] == 0:
            per_class[name] = {"instances": 0, "ap50": None, "ap50_95": None, "precision": None, "recall": None}
            continue
        order = np.argsort(-sc[mask])
        tpc = tp[mask][order]
        sc_c = sc[mask][order]
        aps = []
        for ti in range(len(IOU_THRESHOLDS)):
            cum_tp = np.cumsum(tpc[:, ti])
            cum_fp = np.cumsum(~tpc[:, ti])
            recall = cum_tp / n_gt[c]
            precision = cum_tp / np.maximum(cum_tp + cum_fp, 1)
            aps.append(_ap(recall, precision) if len(recall) else 0.0)
        sel = sc_c >= conf_for_pr
        tp_at = int(tpc[sel, 0].sum())
        p = tp_at / max(int(sel.sum()), 1) if sel.any() else 0.0
        r = tp_at / n_gt[c]
        per_class[name] = {"instances": int(n_gt[c]), "ap50": round(aps[0], 4),
                           "ap50_95": round(float(np.mean(aps)), 4), "precision": round(p, 4), "recall": round(r, 4)}
        ap50s.append(aps[0])
        ap5095s.append(float(np.mean(aps)))
        precs.append(p)
        recs.append(r)

    mean = lambda xs: round(float(np.mean(xs)), 4) if xs else 0.0  # noqa: E731
    return {"precision": mean(precs), "recall": mean(recs), "map50": mean(ap50s), "map50_95": mean(ap5095s),
            "num_images": len(results), "instances": int(n_gt.sum()), "conf_for_pr": conf_for_pr,
            "per_class": per_class}
