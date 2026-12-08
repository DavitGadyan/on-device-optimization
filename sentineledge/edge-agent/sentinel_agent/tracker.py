"""Greedy IoU tracker: enough identity for cooldowns, dwell and line crossing on a fixed camera."""

from __future__ import annotations

from dataclasses import dataclass, field

from edge_shared.schemas import Detection

from .geometry import iou


@dataclass
class Track:
    track_id: int
    class_name: str
    box: tuple[float, float, float, float]
    confidence: float
    first_seen: float
    last_seen: float
    hits: int = 1
    misses: int = 0
    anchors: list[tuple[float, float]] = field(default_factory=list)  # normalised bottom-centre history

    @property
    def anchor(self) -> tuple[float, float]:
        return self.anchors[-1]

    @property
    def previous_anchor(self) -> tuple[float, float] | None:
        return self.anchors[-2] if len(self.anchors) > 1 else None


class IouTracker:
    def __init__(self, iou_threshold: float = 0.3, max_misses: int = 8, min_hits: int = 2) -> None:
        self.iou_threshold = iou_threshold
        self.max_misses = max_misses
        self.min_hits = min_hits
        self.tracks: dict[int, Track] = {}
        self._next = 1

    def update(self, detections: list[Detection], now: float, frame_w: int, frame_h: int) -> list[Track]:
        """Match detections to tracks (same class, highest IoU first); return confirmed tracks seen this frame."""
        pairs = []
        for di, d in enumerate(detections):
            box = (d.x1, d.y1, d.x2, d.y2)
            for tid, t in self.tracks.items():
                if t.class_name == d.class_name:
                    score = iou(box, t.box)
                    if score >= self.iou_threshold:
                        pairs.append((score, di, tid))
        pairs.sort(reverse=True)
        used_d, used_t = set(), set()
        for _, di, tid in pairs:
            if di in used_d or tid in used_t:
                continue
            used_d.add(di)
            used_t.add(tid)
            self._apply(self.tracks[tid], detections[di], now, frame_w, frame_h)
        for di, d in enumerate(detections):
            if di not in used_d:
                t = Track(self._next, d.class_name, (d.x1, d.y1, d.x2, d.y2), d.confidence, now, now)
                t.anchors.append(self._anchor(d, frame_w, frame_h))
                self.tracks[self._next] = t
                used_t.add(self._next)
                self._next += 1
        for tid in list(self.tracks):
            if tid not in used_t:
                self.tracks[tid].misses += 1
                if self.tracks[tid].misses > self.max_misses:
                    del self.tracks[tid]
        return [t for t in self.tracks.values() if t.misses == 0 and t.hits >= self.min_hits]

    @staticmethod
    def _anchor(d: Detection, w: int, h: int) -> tuple[float, float]:
        # Feet, not box centre: zones are drawn on the floor. Kept just inside the frame so a zone that
        # reaches the bottom edge still contains people whose boxes are cut by it.
        return (min((d.x1 + d.x2) / 2 / w, 0.999), min(d.y2 / h, 0.999))

    def _apply(self, t: Track, d: Detection, now: float, w: int, h: int) -> None:
        t.box = (d.x1, d.y1, d.x2, d.y2)
        t.confidence = d.confidence
        t.last_seen = now
        t.hits += 1
        t.misses = 0
        t.anchors.append(self._anchor(d, w, h))
        del t.anchors[:-30]
