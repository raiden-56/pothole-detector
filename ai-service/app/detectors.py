"""Detector backends.

* OnnxDetector       — default production path (ONNX Runtime, CPU or CUDA), no PyTorch.
* UltralyticsDetector — loads .pt weights directly (needs `pip install ultralytics`).
* DemoDetector       — used when no model is configured. Returns NO detections and says so.
"""
from __future__ import annotations

import ast
import json
import logging
import threading
import time
from pathlib import Path
from typing import Protocol

import numpy as np

from app.config import Settings
from app.postprocess import Detection, decode_yolo, letterbox, scale_boxes, to_tensor

log = logging.getLogger("ai.detector")


class Detector(Protocol):
    mode: str  # "model" | "demo"
    message: str | None

    def info(self) -> dict: ...
    def detect(self, img_bgr: np.ndarray) -> list[Detection]: ...


def _parse_names(raw) -> list[str] | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return [str(raw[k]) for k in sorted(raw, key=lambda x: int(x))]
    if isinstance(raw, (list, tuple)):
        return [str(x) for x in raw]
    text = str(raw).strip()
    for parser in (json.loads, ast.literal_eval):
        try:
            return _parse_names(parser(text))
        except (ValueError, SyntaxError, TypeError):
            continue
    return [s.strip() for s in text.split(",") if s.strip()] or None


class DemoDetector:
    mode = "demo"

    def __init__(self, settings: Settings, reason: str) -> None:
        self.settings = settings
        self.message = (f"Demo mode: {reason}. No detections are produced until a trained model is configured "
                        "(set MODEL_PATH).")

    def info(self) -> dict:
        return {"mode": self.mode, "message": self.message,
                "model": {"name": None, "version": None, "backend": None, "classes": []}}

    def detect(self, img_bgr: np.ndarray) -> list[Detection]:
        return []


class OnnxDetector:
    mode = "model"
    message = None

    def __init__(self, settings: Settings, path: str) -> None:
        import onnxruntime as ort

        self.settings = settings
        providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider")
                     if p in ort.get_available_providers()]
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(path, sess_options=opts, providers=providers)
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        self.dtype = np.float16 if "float16" in inp.type else np.float32
        shape = inp.shape
        self.size = shape[2] if isinstance(shape[2], int) and shape[2] > 0 else settings.input_size
        meta = self.session.get_modelmeta().custom_metadata_map
        self.names = (_parse_names(meta.get("names")) or _parse_names(settings.model_classes)
                      or _sidecar_names(path))
        if not self.names:
            raise ValueError("Model has no class names: export with Ultralytics, set MODEL_CLASSES, or add "
                             "<model>.names.json")
        self.version = meta.get("version_tag") or settings.model_version
        self.providers = self.session.get_providers()

    def info(self) -> dict:
        return {"mode": self.mode, "message": None, "model": {
            "name": self.settings.model_name, "version": self.version, "backend": "onnxruntime",
            "providers": self.providers, "classes": self.names, "input_size": self.size,
            "conf_threshold": self.settings.conf_threshold, "iou_threshold": self.settings.iou_threshold}}

    def detect(self, img_bgr: np.ndarray) -> list[Detection]:
        lb, info = letterbox(img_bgr, self.size)
        out = self.session.run(None, {self.input_name: to_tensor(lb, self.dtype)})[0]
        boxes, scores, cls = decode_yolo(out.astype(np.float32), len(self.names), self.settings.conf_threshold,
                                         self.settings.iou_threshold, self.settings.max_detections)
        boxes = scale_boxes(boxes, info)
        return [Detection(self.names[int(c)], int(c), float(s), tuple(float(v) for v in b))
                for b, s, c in zip(boxes, scores, cls) if (b[2] - b[0]) > 1 and (b[3] - b[1]) > 1]


class UltralyticsDetector:
    mode = "model"
    message = None

    def __init__(self, settings: Settings, path: str) -> None:
        from ultralytics import YOLO  # optional dependency (AGPL-3.0)

        self.settings = settings
        self.model = YOLO(path)
        self.names = _parse_names(self.model.names) or []
        self._lock = threading.Lock()

    def info(self) -> dict:
        return {"mode": self.mode, "message": None, "model": {
            "name": self.settings.model_name, "version": self.settings.model_version, "backend": "ultralytics",
            "classes": self.names, "input_size": self.settings.input_size,
            "conf_threshold": self.settings.conf_threshold, "iou_threshold": self.settings.iou_threshold}}

    def detect(self, img_bgr: np.ndarray) -> list[Detection]:
        with self._lock:
            res = self.model.predict(img_bgr, imgsz=self.settings.input_size, conf=self.settings.conf_threshold,
                                     iou=self.settings.iou_threshold, max_det=self.settings.max_detections,
                                     verbose=False)[0]
        out = []
        for b, s, c in zip(res.boxes.xyxy.cpu().numpy(), res.boxes.conf.cpu().numpy(),
                           res.boxes.cls.cpu().numpy()):
            out.append(Detection(self.names[int(c)], int(c), float(s), tuple(float(v) for v in b)))
        return out


def _sidecar_names(path: str) -> list[str] | None:
    side = Path(path).with_suffix(Path(path).suffix + ".names.json")
    if side.exists():
        return _parse_names(side.read_text(encoding="utf-8"))
    return None


def load_detector(settings: Settings) -> Detector:
    path = settings.model_path.strip()
    if not path:
        return DemoDetector(settings, "MODEL_PATH is not set")
    if not Path(path).is_file():
        return DemoDetector(settings, f"model file '{path}' not found")
    backend = settings.model_backend
    if backend == "auto":
        backend = "onnx" if path.endswith(".onnx") else "ultralytics"
    started = time.perf_counter()
    try:
        det = OnnxDetector(settings, path) if backend == "onnx" else UltralyticsDetector(settings, path)
    except Exception as exc:  # noqa: BLE001 - surface clearly instead of crashing the service
        log.exception("Model failed to load")
        return DemoDetector(settings, f"model failed to load ({exc.__class__.__name__}: {exc})")
    log.info("Model loaded", extra={"backend": backend, "path": path,
                                    "ms": round((time.perf_counter() - started) * 1000)})
    return det
