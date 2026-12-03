"""SmartRoad AI inference service. Stateless; holds no database credentials."""
from __future__ import annotations

import json
import logging
import os
import tempfile
import time

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.detectors import Detector, load_detector
from app.imaging import ImageError, annotate, decode_image, to_jpeg_b64, visual_features
from app.video import VideoError, VideoOptions, process_video

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("ai")

app = FastAPI(title="SmartRoad AI — inference service", version="1.0.0",
              description="YOLO road-damage detection. `mode: demo` means no trained model is loaded and "
                          "no detections are produced.")

_detector: Detector | None = None


def get_detector() -> Detector:
    global _detector
    if _detector is None:
        _detector = load_detector(get_settings())
    return _detector


def set_detector(det: Detector | None) -> None:
    """For tests."""
    global _detector
    _detector = det


def check_key(x_api_key: str | None = Header(default=None), settings: Settings = Depends(get_settings)) -> None:
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(401, "Invalid API key")


@app.exception_handler(ImageError)
async def _image_error(_, exc: ImageError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(VideoError)
async def _video_error(_, exc: VideoError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.on_event("startup")
def _warm() -> None:
    det = get_detector()
    log.info(f"AI service ready in mode={det.mode}")


@app.get("/health")
def health():
    det = get_detector()
    return {"status": "ok", "mode": det.mode}


@app.get("/v1/model", dependencies=[Depends(check_key)])
def model_info():
    return get_detector().info()


def _read_limited(file: UploadFile, max_mb: int) -> bytes:
    data = file.file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise HTTPException(413, f"File larger than {max_mb} MB")
    if not data:
        raise HTTPException(400, "Empty file")
    return data


@app.post("/v1/detect", dependencies=[Depends(check_key)])
def detect(file: UploadFile = File(...), annotate_image: bool = Query(True, alias="annotate"),
           settings: Settings = Depends(get_settings)):
    det = get_detector()
    img = decode_image(_read_limited(file, settings.max_image_mb), settings.max_image_pixels)
    h, w = img.shape[:2]
    started = time.perf_counter()
    dets = det.detect(img)
    elapsed = (time.perf_counter() - started) * 1000
    info = det.info()
    out = []
    for d in dets:
        out.append({"label": d.label, "class_id": d.class_id, "confidence": round(d.confidence, 4),
                    "box": [round(v, 1) for v in d.box], "area_ratio": round(d.area() / (w * h), 5),
                    "visual": visual_features(img, d.box)})
    return {
        "mode": det.mode,
        "message": det.message,
        "model": info.get("model"),
        "image": {"width": w, "height": h},
        "detections": out,
        "annotated_image_b64": to_jpeg_b64(annotate(img, dets)) if (annotate_image and dets) else None,
        "inference_ms": round(elapsed, 1),
    }


@app.post("/v1/detect/video", dependencies=[Depends(check_key)])
def detect_video(file: UploadFile = File(...), gps_track: str | None = Form(None),
                 sample_fps: float | None = Form(None), settings: Settings = Depends(get_settings)):
    det = get_detector()
    track = None
    if gps_track:
        try:
            track = sorted(({"t": float(p["t"]), "lat": float(p["lat"]), "lon": float(p["lon"])}
                            for p in json.loads(gps_track)), key=lambda p: p["t"])
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(400, "gps_track must be a JSON list of {t, lat, lon}") from exc
    data = _read_limited(file, settings.max_video_mb)
    opts = VideoOptions(sample_fps=min(sample_fps or settings.video_sample_fps, 15.0),
                        max_frames=settings.video_max_frames, max_seconds=settings.max_video_seconds,
                        dedupe_hamming=settings.video_dedupe_hamming, max_keyframes=settings.video_max_keyframes)
    fd, path = tempfile.mkstemp(suffix=".video")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        started = time.perf_counter()
        result = process_video(path, det, opts, track)
        result["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    return {"mode": det.mode, "message": det.message, "model": det.info().get("model"), **result}
