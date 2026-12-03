# Training the road-damage model

The repository ships **no model weights**. A COCO-pretrained YOLO does not know road damage; using
one would produce meaningless boxes. Until you train and deploy a model the AI service runs in
**demo mode** and every report says so.

## 0. Environment

Use Google Colab (free GPU) with `ai-service/training/SmartRoad_Training.ipynb`, or locally:

```bash
cd ai-service
python -m venv .venv-train && . .venv-train/bin/activate   # Windows: .venv-train\Scripts\activate
pip install -r training/requirements-train.txt
```

## 1. Dataset — RDD2022

* Paper: Arya et al., *RDD2022: A multi-national image dataset for automatic Road Damage Detection* (2022).
* Get it from the official release linked from the paper / the CRDDC GitHub organisation, and
  **read its licence there before use** (record it in `datasets/SOURCES.md`). Cite the paper.
* It includes an **India** subset (plus Japan, Czech, Norway, United States, China).

```bash
python training/prepare_rdd2022.py --rdd-root /data/RDD2022 --out datasets/smartroad \
  --countries India Japan Czech --val 0.1 --test 0.1
```

* Labels mapped: `D40→pothole`, `D00→longitudinal_crack`, `D10→transverse_crack`, `D20→alligator_crack`.
  Others (faded markings, manholes, "Repair") are dropped on purpose (`training/classes.py`).
* `surface_deterioration` and `damaged_patch` have **no RDD2022 labels**. The script warns; the model
  will not predict them until you add your own annotations (step 2).
* Splits come from a stable hash of the file name. **`test/` is the held-out set — never train on it.**

## 2. Own annotations (recommended for Indian roads)

See `ai-service/annotation/README.md` (Label Studio config + labelling guide). The fastest loop:
admins verify / relabel / add boxes in SmartRoad → *Super admin → AI models → Export verified
annotations* → merge:

```bash
python training/merge_datasets.py --src exports/verified --src-names exports/verified/data.yaml \
  --dst datasets/smartroad --prefix verified
```

## 3. Train (fine-tune from COCO-pretrained weights)

```bash
python training/train.py --data datasets/smartroad/data.yaml --model yolov8s.pt --epochs 100 --imgsz 640 --device 0
```

`yolov8n.pt` is faster (CPU-friendly inference), `yolov8s.pt` / `yolo11s.pt` are a good balance.
Augmentation avoids vertical flips (not realistic for road cameras).

## 4. Evaluate on the held-out test split

```bash
python training/evaluate.py --weights runs/smartroad/train/weights/best.pt --data datasets/smartroad/data.yaml
```

Writes `evaluation.json` (precision, recall, mAP50, mAP50-95, per-class AP). Report **these**
numbers, not validation-set numbers.

## 5. Export to ONNX and verify the deployed path

```bash
python training/export_onnx.py --weights runs/smartroad/train/weights/best.pt --out models/smartroad.onnx
python training/evaluate.py --onnx models/smartroad.onnx --split-dir datasets/smartroad/test --out evaluation_onnx.json
# gated pytest: fails if mAP50 on the held-out split drops below the threshold
MODEL_PATH=models/smartroad.onnx TEST_DATASET=datasets/smartroad/test MIN_MAP50=0.35 pytest tests/test_model_evaluation.py
```

The second evaluation runs the exact production code (letterbox → ONNX Runtime → decode → NMS), so it
catches export or preprocessing mismatches.

## 6. Deploy and register

1. Copy `smartroad.onnx` into `ai-service/models/`.
2. Set `MODEL_PATH=/models/smartroad.onnx` and `MODEL_VERSION=1.0.0` (compose `.env`) and restart
   `ai-service`. `GET :8001/v1/model` must show `"mode": "model"` and your class names.
3. Register the version and its metrics:
   ```bash
   SMARTROAD_PASSWORD=... python training/register_model.py --api http://localhost:8000/api/v1 \
     --email superadmin@smartroad.local --name smartroad-yolo --version 1.0.0 --architecture yolov8s \
     --file-uri models/smartroad.onnx --evaluation evaluation_onnx.json --activate
   ```
4. *Super admin → AI models* shows whether the running model matches the registry.

## What the numbers mean

mAP50 on RDD2022-style data is typically well below object-detection benchmarks on everyday objects
(cracks are thin, ambiguous and inconsistently labelled). Judge the model per class and on images
from the roads you will actually serve — and keep humans in the review loop.
