import json

import cv2
import numpy as np

from app.imaging import dhash, hamming
from app.postprocess import Detection
from app.tracking import IoUTracker
from app.video import VideoOptions, interpolate_gps, process_video
from tests.conftest import SquareDetector


def make_video(path, frames=60, fps=10, static_frames=20):
    """The road texture scrolls and a bright square moves down the frame (a pothole approaching a
    dash-cam while driving), then the car stops and the frame stays still."""
    w, h = 320, 240
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (w, h))
    assert writer.isOpened()
    rng = np.random.default_rng(0)
    coarse = rng.integers(30, 110, size=(24, 16, 3), dtype=np.uint8)
    texture = cv2.resize(coarse, (w, h * 2), interpolation=cv2.INTER_CUBIC)
    frame = texture[:h].copy()
    for i in range(frames):
        frame = np.roll(texture, i * 3, axis=0)[:h].copy()
        y = min(20 + i * 2, 180)
        cv2.rectangle(frame, (140, y), (180, y + 30), (255, 255, 255), -1)
        writer.write(frame)
    for _ in range(static_frames):
        writer.write(frame)
    writer.release()


def test_tracker_links_moving_object():
    tr = IoUTracker()
    for f in range(5):
        tr.update([Detection("pothole", 0, 0.5 + f * 0.1, (100, 50 + f * 8, 140, 80 + f * 8))], f, f / 10)
    tracks = tr.all_tracks()
    assert len(tracks) == 1 and tracks[0].hits == 5 and tracks[0].best_frame == 4


def test_tracker_separates_distant_objects():
    tr = IoUTracker()
    tr.update([Detection("pothole", 0, 0.9, (0, 0, 10, 10)), Detection("pothole", 0, 0.9, (200, 200, 210, 210))],
              0, 0)
    tr.update([Detection("pothole", 0, 0.9, (1, 1, 11, 11))], 1, 0.1)
    assert len(tr.all_tracks()) == 2


def test_gps_interpolation():
    track = [{"t": 0, "lat": 10.0, "lon": 70.0}, {"t": 10, "lat": 11.0, "lon": 71.0}]
    assert interpolate_gps(track, 5) == (10.5, 70.5)
    assert interpolate_gps(track, -1) == (10.0, 70.0)
    assert interpolate_gps(track, 99) == (11.0, 71.0)
    assert interpolate_gps(None, 3) == (None, None)


def test_dhash_detects_near_duplicates():
    a = np.random.default_rng(1).integers(0, 255, size=(120, 160, 3), dtype=np.uint8)
    b = a.copy()
    b[0, 0] = 0
    c = np.random.default_rng(2).integers(0, 255, size=(120, 160, 3), dtype=np.uint8)
    assert hamming(dhash(a), dhash(b)) <= 2
    assert hamming(dhash(a), dhash(c)) > 10


def test_video_pipeline_consolidates_one_damage(tmp_path):
    path = tmp_path / "drive.avi"
    make_video(path)
    gps = [{"t": 0, "lat": 12.97, "lon": 77.59}, {"t": 8, "lat": 12.98, "lon": 77.60}]
    res = process_video(str(path), SquareDetector(), VideoOptions(sample_fps=5), gps)
    v = res["video"]
    assert v["frames_sampled"] > 5
    assert v["frames_skipped_duplicate"] >= 5  # the parked frames were not re-analysed
    assert len(res["damages"]) == 1, json.dumps(res["damages"], indent=1)
    d = res["damages"][0]
    assert d["label"] == "pothole" and d["hits"] >= 5
    assert 12.97 <= d["latitude"] <= 12.98
    assert len(res["keyframes"]) == 1 and res["keyframes"][0]["track_ids"] == [d["track_id"]]


def test_video_api(client, square_detector, tmp_path):
    path = tmp_path / "drive.avi"
    make_video(path, frames=30, static_frames=0)
    with open(path, "rb") as f:
        r = client.post("/v1/detect/video", files={"file": ("drive.avi", f, "video/x-msvideo")},
                        data={"gps_track": json.dumps([{"t": 0, "lat": 1, "lon": 2}])})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "model" and len(body["damages"]) == 1 and body["damages"][0]["latitude"] == 1
    bad = client.post("/v1/detect/video", files={"file": ("x.mp4", b"\x00" * 100, "video/mp4")})
    assert bad.status_code == 400
