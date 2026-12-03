"""Image decoding/validation, per-box visual features, annotation drawing, frame hashing."""
from __future__ import annotations

import base64

import cv2
import numpy as np

from app.postprocess import Detection

PALETTE = {
    "pothole": (12, 65, 194), "alligator_crack": (9, 83, 180), "longitudinal_crack": (15, 124, 77),
    "transverse_crack": (18, 98, 63), "surface_deterioration": (60, 83, 87), "damaged_patch": (18, 52, 154),
}


class ImageError(ValueError):
    pass


def decode_image(data: bytes, max_pixels: int) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    # Check header dimensions cheaply before full decode isn't available in cv2; decode with reduced flag first
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ImageError("Could not decode image (JPEG/PNG/WebP expected)")
    h, w = img.shape[:2]
    if h * w > max_pixels:
        raise ImageError("Image resolution too large")
    return img


def visual_features(img: np.ndarray, box: tuple[float, float, float, float]) -> dict:
    """Simple, explainable cues used by the severity engine (all in 0..1).

    dark_ratio:   share of pixels much darker than the image median (deep potholes, water, shadow)
    edge_density: share of Canny edge pixels (crack density / broken edges)
    """
    h, w = img.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in box)
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return {"dark_ratio": 0.0, "edge_density": 0.0}
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    crop = gray[y1:y2, x1:x2]
    median = float(np.median(gray))
    dark = float((crop < 0.6 * median).mean()) if median > 0 else 0.0
    edges = cv2.Canny(crop, 60, 160)
    return {"dark_ratio": round(dark, 4), "edge_density": round(float((edges > 0).mean()), 4)}


def annotate(img: np.ndarray, detections: list[Detection]) -> np.ndarray:
    out = img.copy()
    thickness = max(2, int(round(min(out.shape[:2]) / 300)))
    scale = max(0.5, min(out.shape[:2]) / 900)
    for d in detections:
        color = PALETTE.get(d.label, (43, 130, 217))
        x1, y1, x2, y2 = (int(round(v)) for v in d.box)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, thickness)
        text = f"{d.label.replace('_', ' ')} {d.confidence:.0%}"
        (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, max(1, thickness - 1))
        ty = max(th + base, y1)
        cv2.rectangle(out, (x1, ty - th - base - 4), (x1 + tw + 6, ty), color, -1)
        cv2.putText(out, text, (x1 + 3, ty - base - 2), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255),
                    max(1, thickness - 1), cv2.LINE_AA)
    return out


def to_jpeg_b64(img: np.ndarray, max_side: int = 1600, quality: int = 85) -> str:
    h, w = img.shape[:2]
    if max(h, w) > max_side:
        r = max_side / max(h, w)
        img = cv2.resize(img, (int(w * r), int(h * r)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ImageError("JPEG encoding failed")
    return base64.b64encode(buf.tobytes()).decode("ascii")


def dhash(img: np.ndarray, size: int = 8) -> int:
    """64-bit difference hash, used to skip near-identical consecutive video frames."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    small = cv2.resize(gray, (size + 1, size), interpolation=cv2.INTER_AREA)
    diff = small[:, 1:] > small[:, :-1]
    value = 0
    for bit in diff.flatten():
        value = (value << 1) | int(bit)
    return value


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()
