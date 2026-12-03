"""Evaluate a model on the held-out TEST split and write metrics JSON for the model registry.

    # Ultralytics evaluator (.pt weights)
    python training/evaluate.py --weights runs/smartroad/train/weights/best.pt --data datasets/smartroad/data.yaml

    # SmartRoad's own deployed ONNX path (letterbox → ONNX Runtime → decode → NMS) — no PyTorch
    python training/evaluate.py --onnx models/best.onnx --split-dir datasets/smartroad/test

Both write evaluation.json with precision, recall, mAP50, mAP50-95 and per-class AP, which
register_model.py uploads to the backend. Report test-split numbers, not validation numbers.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def eval_ultralytics(weights: str, data: str, imgsz: int) -> dict:
    from ultralytics import YOLO

    model = YOLO(weights)
    m = model.val(data=data, split="test", imgsz=imgsz, conf=0.001, iou=0.6)
    names = model.names
    per_class = {}
    for i, c in enumerate(m.box.ap_class_index):
        per_class[names[int(c)]] = {"ap50": round(float(m.box.ap50[i]), 4), "ap50_95": round(float(m.box.ap[i]), 4)}
    return {"evaluator": "ultralytics", "precision": round(float(m.box.mp), 4), "recall": round(float(m.box.mr), 4),
            "map50": round(float(m.box.map50), 4), "map50_95": round(float(m.box.map), 4), "per_class": per_class}


def eval_onnx(onnx_path: str, split_dir: Path) -> dict:
    import numpy as np

    from app.config import Settings
    from app.detectors import load_detector
    from app.metrics import ImageResult, evaluate
    from tests.test_model_evaluation import _load_yolo_split

    det = load_detector(Settings(model_path=onnx_path, conf_threshold=0.001, iou_threshold=0.6, max_detections=300))
    if det.mode != "model":
        raise SystemExit(det.message)
    names = det.info()["model"]["classes"]
    results = []
    for img, gt, gtc in _load_yolo_split(split_dir):
        preds = det.detect(img)
        results.append(ImageResult(gt, gtc, np.array([p.box for p in preds], float).reshape(-1, 4),
                                   np.array([p.confidence for p in preds]), np.array([p.class_id for p in preds])))
    return {"evaluator": "smartroad-onnx", **evaluate(results, len(names), names)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--weights")
    p.add_argument("--data")
    p.add_argument("--onnx")
    p.add_argument("--split-dir", type=Path)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--dataset-name", default="RDD2022 + SmartRoad verified (held-out test)")
    p.add_argument("--out", default="evaluation.json")
    args = p.parse_args()
    if args.onnx:
        report = eval_onnx(args.onnx, args.split_dir)
    elif args.weights and args.data:
        report = eval_ultralytics(args.weights, args.data, args.imgsz)
    else:
        raise SystemExit("Use --weights + --data, or --onnx + --split-dir")
    report["dataset"] = args.dataset_name
    report["split"] = "test"
    Path(args.out).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
