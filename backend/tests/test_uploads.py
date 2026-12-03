from urllib.parse import parse_qs, urlparse

from app.core.config import settings
from tests.conftest import API, BLR, jpeg_bytes, submit


def _post(client, headers, files):
    return client.post(f"{API}/reports", headers=headers, files=files,
                       data={"latitude": BLR[0], "longitude": BLR[1]})


def test_rejects_non_media_file(client, citizen):
    r = _post(client, citizen, [("files", ("evil.jpg", b"#!/bin/sh\nrm -rf /", "image/jpeg"))])
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "unsupported_media_type"


def test_rejects_corrupt_image_with_valid_magic(client, citizen):
    r = _post(client, citizen, [("files", ("x.jpg", b"\xff\xd8\xff\xe0" + b"garbage" * 50, "image/jpeg"))])
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_image"


def test_rejects_too_many_files(client, citizen):
    files = [("files", (f"{i}.jpg", jpeg_bytes(), "image/jpeg")) for i in range(6)]
    assert _post(client, citizen, files).status_code == 400


def test_rejects_oversized_image(client, citizen, monkeypatch):
    monkeypatch.setattr(settings, "max_image_mb", 0)
    r = _post(client, citizen, [("files", ("a.jpg", jpeg_bytes(), "image/jpeg"))])
    assert r.status_code == 413


def test_rejects_mixed_video_and_images(client, citizen):
    video = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 100
    files = [("files", ("a.mp4", video, "video/mp4")), ("files", ("b.jpg", jpeg_bytes(), "image/jpeg"))]
    r = _post(client, citizen, files)
    assert r.status_code == 400 and r.json()["error"]["code"] == "mixed_media"


def test_signed_media_urls(client, citizen):
    rep = submit(client, citizen)
    detail = client.get(f"{API}/reports/{rep['id']}", headers=citizen).json()
    url = next(m["url"] for m in detail["media"] if m["kind"] == "image")
    parsed = urlparse(url)
    ok = client.get(parsed.path + "?" + parsed.query)
    assert ok.status_code == 200 and ok.content[:3] == b"\xff\xd8\xff"
    q = parse_qs(parsed.query)
    tampered = client.get(parsed.path, params={"key": q["key"][0].replace(".jpg", ".png"), "exp": q["exp"][0],
                                               "sig": q["sig"][0]})
    assert tampered.status_code == 403
    expired = client.get(parsed.path, params={"key": q["key"][0], "exp": "1", "sig": q["sig"][0]})
    assert expired.status_code == 403
    traversal = client.get(parsed.path, params={"key": "../../etc/passwd", "exp": q["exp"][0], "sig": "x"})
    assert traversal.status_code in (400, 403)


def test_live_frame_inference(client, citizen):
    r = client.post(f"{API}/inference/frame", headers=citizen,
                    files={"file": ("f.jpg", jpeg_bytes(size=(320, 240)), "image/jpeg")})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "model"
    assert {d["category_code"] for d in body["detections"]} == {"pothole", "longitudinal_crack"}


def test_live_frame_ai_down(client, citizen, fake_ai):
    fake_ai.mode = "down"
    r = client.post(f"{API}/inference/frame", headers=citizen,
                    files={"file": ("f.jpg", jpeg_bytes(size=(320, 240)), "image/jpeg")})
    assert r.status_code == 503
