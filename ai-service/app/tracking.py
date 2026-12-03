"""Lightweight multi-object tracker (greedy IoU + centre-distance association), sufficient to link
the same road defect across consecutive dash-cam frames so it is reported once."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from app.postprocess import Detection, iou_matrix


@dataclass
class Track:
    track_id: int
    boxes: list[tuple[float, float, float, float]] = field(default_factory=list)
    labels: Counter = field(default_factory=Counter)
    confidences: list[float] = field(default_factory=list)
    frames: list[int] = field(default_factory=list)
    best_conf: float = 0.0
    best_frame: int = -1
    best_time: float = 0.0
    best_box: tuple[float, float, float, float] = (0, 0, 0, 0)
    missed: int = 0

    @property
    def label(self) -> str:
        return self.labels.most_common(1)[0][0]

    @property
    def hits(self) -> int:
        return len(self.frames)

    def add(self, det: Detection, frame: int, t: float) -> bool:
        """Returns True when this detection becomes the track's best view."""
        self.boxes.append(det.box)
        self.labels[det.label] += 1
        self.confidences.append(det.confidence)
        self.frames.append(frame)
        self.missed = 0
        if det.confidence > self.best_conf:
            self.best_conf, self.best_frame, self.best_time, self.best_box = det.confidence, frame, t, det.box
            return True
        return False


class IoUTracker:
    def __init__(self, iou_threshold: float = 0.2, max_missed: int = 4, centre_factor: float = 0.75) -> None:
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self.centre_factor = centre_factor
        self.active: list[Track] = []
        self.finished: list[Track] = []
        self._next = 1

    def _centre_ok(self, a, b) -> bool:
        ca = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2)
        cb = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        scale = max(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1], 1.0)
        return np.hypot(ca[0] - cb[0], ca[1] - cb[1]) <= self.centre_factor * scale

    def update(self, detections: list[Detection], frame: int, t: float) -> list[tuple[Track, bool, Detection]]:
        """Associate detections; returns [(track, became_best, detection)] for every detection."""
        results: list[tuple[Track, bool, Detection]] = []
        if self.active and detections:
            prev = np.array([tr.boxes[-1] for tr in self.active], dtype=np.float32)
            cur = np.array([d.box for d in detections], dtype=np.float32)
            ious = iou_matrix(prev, cur)
            pairs = sorted(((ious[i, j], i, j) for i in range(len(self.active)) for j in range(len(detections))),
                           reverse=True)
            used_t, used_d = set(), set()
            for score, i, j in pairs:
                if i in used_t or j in used_d:
                    continue
                tr, det = self.active[i], detections[j]
                if score >= self.iou_threshold or (det.label in tr.labels and self._centre_ok(tr.boxes[-1], det.box)):
                    used_t.add(i)
                    used_d.add(j)
                    results.append((tr, tr.add(det, frame, t), det))
            unmatched = [d for j, d in enumerate(detections) if j not in used_d]
            for i, tr in enumerate(self.active):
                if i not in used_t:
                    tr.missed += 1
        else:
            unmatched = list(detections)
            for tr in self.active:
                tr.missed += 1
        for det in unmatched:
            tr = Track(self._next)
            self._next += 1
            results.append((tr, tr.add(det, frame, t), det))
            self.active.append(tr)
        still = []
        for tr in self.active:
            (self.finished if tr.missed > self.max_missed else still).append(tr)
        self.active = still
        return results

    def all_tracks(self) -> list[Track]:
        return self.finished + self.active
