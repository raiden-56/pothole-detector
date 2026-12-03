"""Metric correctness tests + a gated evaluation of the real model on a held-out test split.

Run the real evaluation with:
    MODEL_PATH=models/best.onnx TEST_DATASET=datasets/smartroad/test MIN_MAP50=0.35 pytest tests/test_model_evaluation.py
TEST_DATASET must be a YOLO-format folder (images/ + labels/) that was NOT used for training.
"""
import os
from pathlib import Path

import numpy as np
import pytest

from app.metrics import ImageResult, evaluate


def _r(gt, gtc, pred, scores, pc):
    return ImageResult(np.array(gt, float).reshape(-1, 4), np.array(gtc, int), np.array(pred, float).reshape(-1, 4),
                       np.array(scores, float), np.array(pc, int))


def test_perfect_predictions():
    res = evaluate([_r([[0, 0, 10, 10]], [0], [[0, 0, 10, 10]], [0.9], [0])], 1)
    assert res["map50"] == 1.0 and res["map50_95"] == 1.0 and res["precision"] == 1.0 and res["recall"] == 1.0


def test_false_positive_and_miss():
    res = evaluate([
        _r([[0, 0, 10, 10], [50, 50, 60, 60]], [0, 0], [[0, 0, 10, 10], [100, 100, 110, 110]], [0.9, 0.8], [0, 0]),
    ], 1)
    assert res["recall"] == 0.5 and res["precision"] == 0.5
    assert 0.4 < res["map50"] < 0.6


def test_wrong_class_is_not_a_match():
    res = evaluate([_r([[0, 0, 10, 10]], [0], [[0, 0, 10, 10]], [0.9], [1])], 2, ["a", "b"])
    assert res["map50"] == 0.0
    assert res["per_class"]["b"]["instances"] == 0 and res["per_class"]["b"]["ap50"] is None


def test_localisation_quality_affects_map50_95_only():
    shifted = [[0, 0, 10, 13]]  # IoU ≈ 0.77
    res = evaluate([_r([[0, 0, 10, 10]], [0], shifted, [0.9], [0])], 1)
    assert res["map50"] == 1.0 and res["map50_95"] < 1.0


def _load_yolo_split(root: Path):
    import cv2

    for img_path in sorted((root / "images").glob("*")):
        lbl = root / "labels" / (img_path.stem + ".txt")
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]
        boxes, classes = [], []
        if lbl.exists():
            for line in lbl.read_text().splitlines():
                c, cx, cy, bw, bh = map(float, line.split()[:5])
                boxes.append([(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h])
                classes.append(int(c))
        yield img, np.array(boxes, float).reshape(-1, 4), np.array(classes, int)


@pytest.mark.skipif(not (os.getenv("MODEL_PATH") and os.getenv("TEST_DATASET")),
                    reason="set MODEL_PATH and TEST_DATASET to evaluate a trained model")
def test_trained_model_meets_minimum_map50():
    from app.config import Settings
    from app.detectors import load_detector

    settings = Settings(model_path=os.environ["MODEL_PATH"], conf_threshold=0.001, iou_threshold=0.6,
                        max_detections=300)
    det = load_detector(settings)
    assert det.mode == "model", det.message
    names = det.info()["model"]["classes"]
    results = []
    for img, gt, gtc in _load_yolo_split(Path(os.environ["TEST_DATASET"])):
        preds = det.detect(img)
        results.append(ImageResult(gt, gtc, np.array([p.box for p in preds], float).reshape(-1, 4),
                                   np.array([p.confidence for p in preds]), np.array([p.class_id for p in preds])))
    assert results, "test dataset is empty"
    report = evaluate(results, len(names), names)
    print(report)
    assert report["map50"] >= float(os.getenv("MIN_MAP50", "0.30"))
