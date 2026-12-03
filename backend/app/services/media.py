"""Upload validation (magic bytes, size, pixel limits), hashing and EXIF GPS extraction."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np
from PIL import ExifTags, Image, UnidentifiedImageError

from app.core.config import settings
from app.core.errors import AppError

IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
VIDEO_TYPES = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}


@dataclass
class ValidatedFile:
    data: bytes
    content_type: str
    ext: str
    kind: str  # image | video
    width: int | None = None
    height: int | None = None
    sha256: str = ""
    phash: str | None = None
    exif_gps: tuple[float, float] | None = None
    exif_time: datetime | None = None


def sniff_type(data: bytes) -> str | None:
    """Detect file type from magic bytes — never trust the client's Content-Type."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        return "video/quicktime" if brand == b"qt  " else "video/mp4"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    return None


def validate_upload(data: bytes, allow_video: bool = True) -> ValidatedFile:
    if not data:
        raise AppError(400, "empty_file", "Uploaded file is empty")
    ctype = sniff_type(data)
    if ctype in IMAGE_TYPES:
        if len(data) > settings.max_image_mb * 1024 * 1024:
            raise AppError(413, "file_too_large", f"Images must be at most {settings.max_image_mb} MB")
        return _validate_image(data, ctype)
    if ctype in VIDEO_TYPES and allow_video:
        if len(data) > settings.max_video_mb * 1024 * 1024:
            raise AppError(413, "file_too_large", f"Videos must be at most {settings.max_video_mb} MB")
        return ValidatedFile(data=data, content_type=ctype, ext=VIDEO_TYPES[ctype], kind="video",
                             sha256=hashlib.sha256(data).hexdigest())
    allowed = "JPEG, PNG, WebP" + (", MP4, MOV, WebM" if allow_video else "")
    raise AppError(415, "unsupported_media_type", f"Unsupported file type. Allowed: {allowed}")


def _validate_image(data: bytes, ctype: str) -> ValidatedFile:
    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise AppError(400, "invalid_image", "File is not a valid image", str(exc)) from exc
    if img.width * img.height > settings.max_image_pixels:
        raise AppError(413, "image_too_large", "Image resolution is too large")
    gps, taken = extract_exif(img)
    return ValidatedFile(data=data, content_type=ctype, ext=IMAGE_TYPES[ctype], kind="image", width=img.width,
                         height=img.height, sha256=hashlib.sha256(data).hexdigest(), phash=phash_hex(img),
                         exif_gps=gps, exif_time=taken)


# ---------- perceptual hashing ----------

def _dct_matrix(n: int) -> np.ndarray:
    k = np.arange(n)[:, None]
    i = np.arange(n)[None, :]
    m = np.cos(np.pi * (2 * i + 1) * k / (2 * n)) * np.sqrt(2.0 / n)
    m[0, :] = np.sqrt(1.0 / n)
    return m


_DCT32 = _dct_matrix(32)


def phash_hex(img: Image.Image) -> str:
    """64-bit DCT perceptual hash (same algorithm as the common pHash definition)."""
    gray = np.asarray(img.convert("L").resize((32, 32), Image.Resampling.LANCZOS), dtype=np.float64)
    dct = _DCT32 @ gray @ _DCT32.T
    low = dct[:8, :8]
    med = np.median(low.flatten()[1:])
    bits = (low > med).flatten()
    value = 0
    for b in bits:
        value = (value << 1) | int(b)
    return f"{value:016x}"


def hamming_hex(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


# ---------- EXIF ----------

def _ratio(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError, ZeroDivisionError):
        num, den = v
        return num / den if den else 0.0


def extract_exif(img: Image.Image) -> tuple[tuple[float, float] | None, datetime | None]:
    try:
        exif = img.getexif()
    except Exception:  # noqa: BLE001 - corrupt EXIF must never break an upload
        return None, None
    if not exif:
        return None, None
    taken = None
    raw_time = exif.get(306)  # DateTime
    if raw_time:
        try:
            taken = datetime.strptime(str(raw_time), "%Y:%m:%d %H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            taken = None
    gps = None
    try:
        gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        if gps_ifd and 2 in gps_ifd and 4 in gps_ifd:
            def dms(values) -> float:
                d, m, s = (_ratio(x) for x in values)
                return d + m / 60 + s / 3600

            lat = dms(gps_ifd[2]) * (-1 if gps_ifd.get(1) in ("S", b"S") else 1)
            lon = dms(gps_ifd[4]) * (-1 if gps_ifd.get(3) in ("W", b"W") else 1)
            if -90 <= lat <= 90 and -180 <= lon <= 180 and not (lat == 0 and lon == 0):
                gps = (lat, lon)
    except Exception:  # noqa: BLE001
        gps = None
    return gps, taken


def image_size(data: bytes) -> tuple[int, int] | None:
    try:
        with Image.open(io.BytesIO(data)) as img:
            return img.width, img.height
    except Exception:  # noqa: BLE001
        return None
