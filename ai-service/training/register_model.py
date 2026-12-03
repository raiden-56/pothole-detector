"""Register a model version and its test-set evaluation with the SmartRoad backend.

    python training/register_model.py --api http://localhost:8000/api/v1 --email superadmin@smartroad.local \
        --name smartroad-yolo --version 1.0.0 --architecture yolov8s --file-uri models/smartroad-v1.onnx \
        --evaluation evaluation.json --activate

The password is read from the SMARTROAD_PASSWORD environment variable (never pass it on the CLI).
"""
import argparse
import json
import os
import sys

import requests


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--api", required=True)
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--architecture")
    p.add_argument("--file-uri")
    p.add_argument("--training-data", default="RDD2022 (selected countries) + SmartRoad verified annotations")
    p.add_argument("--evaluation", help="evaluation.json from training/evaluate.py")
    p.add_argument("--activate", action="store_true")
    args = p.parse_args()

    password = os.environ.get("SMARTROAD_PASSWORD")
    if not password:
        sys.exit("Set SMARTROAD_PASSWORD")
    s = requests.Session()
    tok = s.post(f"{args.api}/auth/login", json={"email": args.email, "password": password}, timeout=30)
    tok.raise_for_status()
    s.headers["Authorization"] = f"Bearer {tok.json()['access_token']}"

    ev = json.loads(open(args.evaluation, encoding="utf-8").read()) if args.evaluation else None
    classes = list(ev.get("per_class", {}).keys()) if ev else []
    r = s.post(f"{args.api}/models", json={"name": args.name, "version": args.version,
                                            "architecture": args.architecture, "file_uri": args.file_uri,
                                            "classes": classes, "training_data": args.training_data}, timeout=30)
    r.raise_for_status()
    mid = r.json()["id"]
    print(f"Registered model version id={mid}")
    if ev:
        body = {k: ev[k] for k in ("precision", "recall", "map50", "map50_95")}
        body.update(dataset=ev.get("dataset", "test"), split=ev.get("split", "test"), num_images=ev.get("num_images"),
                    per_class=ev.get("per_class", {}), notes=f"evaluator={ev.get('evaluator')}")
        s.post(f"{args.api}/models/{mid}/evaluations", json=body, timeout=30).raise_for_status()
        print("Evaluation uploaded")
    if args.activate:
        s.post(f"{args.api}/models/{mid}/activate", timeout=30).raise_for_status()
        print("Marked active in registry (deploy the ONNX file to the AI service and restart it)")


if __name__ == "__main__":
    main()
