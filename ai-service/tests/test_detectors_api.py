import base64

import cv2
import numpy as np
import pytest

from app.config import Settings
from app.detectors import DemoDetector, OnnxDetector, load_detector
from app.main import set_detector
from tests.conftest import build_constant_yolo_onnx

NAMES = {0: "pothole", 1: "longitudinal_crack"}


@pytest.fixture
def onnx_model(tmp_path):
    out = np.array([
        # cx, cy, w, h, s0, s1   (letterbox space, 640x640)
        [320, 320, 100, 50, 0.92, 0.05],
        [322, 321, 100, 50, 0.60, 0.05],  # duplicate → NMS
        [100, 220, 40, 40, 0.05, 0.81],
    ], dtype=np.float32).T[None]
    path = tmp_path / "tiny.onnx"
    build_constant_yolo_onnx(path, out, NAMES)
    return str(path)


def _jpeg(w=1280, h=640):
    img = np.full((h, w, 3), 120, dtype=np.uint8)
    cv2.rectangle(img, (540, 270), (740, 370), (20, 20, 20), -1)
    ok, buf = cv2.imencode(".jpg", img)
    return buf.tobytes()


def test_onnx_detector_end_to_end(onnx_model):
    det = OnnxDetector(Settings(model_path=onnx_model), onnx_model)
    assert det.names == ["pothole", "longitudinal_crack"]
    img = cv2.imdecode(np.frombuffer(_jpeg(), np.uint8), cv2.IMREAD_COLOR)
    found = sorted(det.detect(img), key=lambda d: d.label)
    assert [d.label for d in found] == ["longitudinal_crack", "pothole"]
    pothole = found[1]
    # letterbox: ratio 0.5, pad_h 160 → (270..370, 295..345 in lb) → original (540, 270, 740, 370)
    np.testing.assert_allclose(pothole.box, (540, 270, 740, 370), atol=1.0)
    assert abs(pothole.confidence - 0.92) < 1e-5


def test_load_detector_falls_back_to_demo(tmp_path):
    assert isinstance(load_detector(Settings(model_path="")), DemoDetector)
    missing = load_detector(Settings(model_path=str(tmp_path / "nope.onnx")))
    assert missing.mode == "demo" and "not found" in missing.message
    broken = tmp_path / "broken.onnx"
    broken.write_bytes(b"not a model")
    assert load_detector(Settings(model_path=str(broken))).mode == "demo"


def test_api_detect_with_real_onnx(client, onnx_model):
    set_detector(OnnxDetector(Settings(model_path=onnx_model), onnx_model))
    try:
        r = client.post("/v1/detect", files={"file": ("road.jpg", _jpeg(), "image/jpeg")})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["mode"] == "model"
        assert body["image"] == {"width": 1280, "height": 640}
        assert len(body["detections"]) == 2
        p = next(d for d in body["detections"] if d["label"] == "pothole")
        assert abs(p["area_ratio"] - (200 * 100) / (1280 * 640)) < 1e-3
        assert p["visual"]["dark_ratio"] > 0.5  # the dark rectangle we drew
        annotated = base64.b64decode(body["annotated_image_b64"])
        assert annotated[:3] == b"\xff\xd8\xff"
        info = client.get("/v1/model").json()
        assert info["model"]["classes"] == ["pothole", "longitudinal_crack"]
    finally:
        set_detector(None)


def test_api_demo_mode_returns_no_detections(client):
    set_detector(DemoDetector(Settings(), "MODEL_PATH is not set"))
    try:
        r = client.post("/v1/detect", files={"file": ("road.jpg", _jpeg(), "image/jpeg")}).json()
        assert r["mode"] == "demo" and r["detections"] == [] and r["annotated_image_b64"] is None
        assert "Demo mode" in r["message"]
        assert client.get("/health").json() == {"status": "ok", "mode": "demo"}
    finally:
        set_detector(None)


def test_api_rejects_bad_input(client, square_detector):
    assert client.post("/v1/detect", files={"file": ("x.jpg", b"not an image", "image/jpeg")}).status_code == 400
    assert client.post("/v1/detect", files={"file": ("x.jpg", b"", "image/jpeg")}).status_code == 400


def test_api_key_enforced(client, square_detector, monkeypatch):
    from app.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(api_key="secret")
    try:
        assert client.get("/v1/model").status_code == 401
        assert client.get("/v1/model", headers={"X-API-Key": "secret"}).status_code == 200
    finally:
        app.dependency_overrides.clear()
