"""Video inspection: frame sampling → near-duplicate frame skip → detection → tracking →
consolidated damages with best keyframe, timestamp and (optional) interpolated GPS."""
from __future__ import annotations

import bisect
from dataclasses import dataclass

import cv2
import numpy as np

from app.detectors import Detector
from app.imaging import annotate, dhash, hamming, to_jpeg_b64, visual_features
from app.postprocess import Detection
from app.tracking import IoUTracker


class VideoError(ValueError):
    pass


@dataclass
class VideoOptions:
    sample_fps: float = 4.0
    max_frames: int = 600
    max_seconds: int = 600
    dedupe_hamming: int = 3
    max_keyframes: int = 20
    min_hits: int = 2
    single_hit_conf: float = 0.5


def interpolate_gps(track: list[dict] | None, t: float) -> tuple[float | None, float | None]:
    """Linear interpolation over a time-sorted [{t, lat, lon}] list; clamps outside the range."""
    if not track:
        return None, None
    times = [p["t"] for p in track]
    if t <= times[0]:
        return track[0]["lat"], track[0]["lon"]
    if t >= times[-1]:
        return track[-1]["lat"], track[-1]["lon"]
    i = bisect.bisect_right(times, t)
    a, b = track[i - 1], track[i]
    span = b["t"] - a["t"] or 1e-9
    f = (t - a["t"]) / span
    return a["lat"] + f * (b["lat"] - a["lat"]), a["lon"] + f * (b["lon"] - a["lon"])


def process_video(path: str, detector: Detector, opts: VideoOptions, gps_track: list[dict] | None = None) -> dict:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise VideoError("Could not open video (MP4/MOV/WebM with H.264/VP8/VP9 expected)")
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
        if not fps or fps != fps or fps > 240:
            fps = 30.0
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = frame_count / fps if frame_count > 0 else 0.0
        if duration > opts.max_seconds:
            raise VideoError(f"Video is {duration:.0f}s long; the limit is {opts.max_seconds}s")
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        step = max(1, int(round(fps / max(opts.sample_fps, 0.1))))

        tracker = IoUTracker()
        best_frames: dict[int, np.ndarray] = {}  # frame index → frame image (only frames that are some track's best)
        best_dets: dict[int, Detection] = {}  # track id → detection at best frame
        prev_hash = None
        sampled = skipped = idx = 0
        while sampled + skipped < opts.max_frames:
            if not cap.grab():
                break
            if idx % step == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                t = idx / fps
                h = dhash(frame)
                if prev_hash is not None and hamming(h, prev_hash) <= opts.dedupe_hamming:
                    skipped += 1
                else:
                    sampled += 1
                    dets = detector.detect(frame)
                    changed = False
                    for tr, became_best, det in tracker.update(dets, idx, t):
                        if became_best:
                            best_dets[tr.track_id] = det
                            best_frames[idx] = frame
                            changed = True
                    if changed:  # drop frames that are no longer any track's best view (bounded memory)
                        in_use = {tr.best_frame for tr in tracker.all_tracks()}
                        for f in [f for f in best_frames if f not in in_use]:
                            del best_frames[f]
                prev_hash = h
            idx += 1
        if frame_count <= 0:
            duration = idx / fps
    finally:
        cap.release()

    tracks = [tr for tr in tracker.all_tracks()
              if tr.hits >= opts.min_hits or tr.best_conf >= opts.single_hit_conf]
    tracks.sort(key=lambda tr: tr.best_conf, reverse=True)

    damages = []
    by_frame: dict[int, list] = {}
    for tr in tracks:
        frame = best_frames.get(tr.best_frame)
        lat, lon = interpolate_gps(gps_track, tr.best_time)
        area_ratio = ((tr.best_box[2] - tr.best_box[0]) * (tr.best_box[3] - tr.best_box[1])) / max(
            width * height, 1)
        damages.append({
            "track_id": tr.track_id, "label": tr.label, "confidence": round(tr.best_conf, 4),
            "mean_confidence": round(float(np.mean(tr.confidences)), 4), "box": [round(v, 1) for v in tr.best_box],
            "area_ratio": round(area_ratio, 5), "frame_index": tr.best_frame, "timestamp_s": round(tr.best_time, 3),
            "first_seen_s": round(tr.frames[0] / fps, 3), "last_seen_s": round(tr.frames[-1] / fps, 3),
            "hits": tr.hits, "latitude": lat, "longitude": lon,
            "visual": visual_features(frame, tr.best_box) if frame is not None else None,
        })
        by_frame.setdefault(tr.best_frame, []).append(tr)

    keyframes = []
    for frame_idx, trs in sorted(by_frame.items(), key=lambda kv: -max(t.best_conf for t in kv[1]))[
                          :opts.max_keyframes]:
        frame = best_frames.get(frame_idx)
        if frame is None:
            continue
        dets = [Detection(t.label, 0, t.best_conf, t.best_box) for t in trs]
        keyframes.append({"frame_index": frame_idx, "timestamp_s": round(frame_idx / fps, 3),
                          "track_ids": [t.track_id for t in trs], "image_b64": to_jpeg_b64(annotate(frame, dets))})
    keyframes.sort(key=lambda k: k["frame_index"])
    return {
        "video": {"fps": round(fps, 3), "frame_count": frame_count, "duration_s": round(duration, 2),
                  "width": width, "height": height, "frames_sampled": sampled,
                  "frames_skipped_duplicate": skipped, "sample_every_n_frames": step,
                  "gps_track_points": len(gps_track or [])},
        "damages": damages,
        "keyframes": keyframes,
    }
