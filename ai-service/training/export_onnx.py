"""Export trained weights to ONNX for the inference service (class names are embedded as metadata).

    python training/export_onnx.py --weights runs/smartroad/train/weights/best.pt --out models/smartroad-v1.onnx
"""
import argparse
import shutil
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--weights", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--half", action="store_true", help="FP16 (GPU inference only)")
    args = p.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.weights)
    exported = model.export(format="onnx", imgsz=args.imgsz, dynamic=False, simplify=True, opset=17,
                            half=args.half, nms=False)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(exported, out)
    import onnx

    meta = {m.key: m.value for m in onnx.load(str(out)).metadata_props}
    print(f"Exported {out} ({out.stat().st_size / 1e6:.1f} MB); classes: {meta.get('names')}")
    print(f"Run the service with:  MODEL_PATH={out} uvicorn app.main:app --port 8001")


if __name__ == "__main__":
    main()
