"""Fine-tune a COCO-pretrained YOLO model on the prepared road-damage dataset (Colab GPU recommended).

    python training/train.py --data datasets/smartroad/data.yaml --model yolov8s.pt --epochs 100 --imgsz 640

Pretrained weights (e.g. yolov8s.pt / yolo11s.pt) are downloaded by Ultralytics on first use.
Ultralytics code and weights are AGPL-3.0 — read docs/LICENSES.md before deploying.
"""
import argparse
import json
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--model", default="yolov8s.pt", help="pretrained starting point, e.g. yolov8s.pt, yolo11s.pt")
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--patience", type=int, default=25)
    p.add_argument("--project", default="runs/smartroad")
    p.add_argument("--name", default="train")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", default=None, help="0 for first GPU, cpu for CPU")
    args = p.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    model.train(
        data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, patience=args.patience,
        project=args.project, name=args.name, seed=args.seed, deterministic=True, device=args.device,
        # road imagery: horizontal flips are fine, vertical flips are not realistic for dash-cams
        fliplr=0.5, flipud=0.0, mosaic=1.0, close_mosaic=10, hsv_v=0.4, degrees=0.0, plots=True,
    )
    best = Path(model.trainer.best)
    val = model.val(data=args.data, split="val", imgsz=args.imgsz)
    summary = {
        "best_weights": str(best), "base_model": args.model, "epochs": args.epochs, "imgsz": args.imgsz,
        "val": {"precision": float(val.box.mp), "recall": float(val.box.mr), "map50": float(val.box.map50),
                "map50_95": float(val.box.map)},
    }
    out = best.parent.parent / "train_summary.json"
    out.write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print(f"\nNext: python training/evaluate.py --weights {best} --data {args.data}   (held-out TEST split)")


if __name__ == "__main__":
    main()
