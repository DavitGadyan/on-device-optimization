"""Rules: intrusion, line crossing, dwell, occupancy, PPE. Pure logic over tracks, so it is unit-tested without video."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .config import Camera, Rules
from .geometry import crossing_direction, point_in_polygon
from .tracker import Track

EventType = Literal["intrusion", "line_crossing", "dwell", "occupancy", "ppe_violation"]


@dataclass
class RuleEvent:
    type: EventType
    camera_id: str
    zone_id: str | None
    track_id: int | None
    class_name: str | None
    confidence: float | None
    details: dict = field(default_factory=dict)

    @property
    def dedupe_key(self) -> tuple:
        # Per-track rules repeat per track; occupancy is a zone-level condition.
        return (self.type, self.camera_id, self.zone_id, None if self.type == "occupancy" else self.track_id)


class RuleEngine:
    """Keeps per-camera state (zone entry times, cooldowns). One engine per camera."""

    def __init__(self, camera: Camera, rules: Rules, ppe_model_classes: set[str]) -> None:
        self.camera = camera
        self.rules = rules
        self.entered: dict[tuple[str, int], float] = {}  # (zone, track) -> first time inside
        self.last_fired: dict[tuple, float] = {}
        self.ppe_active = all(c in ppe_model_classes for c in rules.ppe_classes)
        self.occupancy: dict[str, int] = {}

    def configure(self, camera: Camera, rules: Rules) -> None:
        self.camera, self.rules = camera, rules

    def _fire(self, ev: RuleEvent, now: float, out: list[RuleEvent]) -> None:
        key = ev.dedupe_key
        last = self.last_fired.get(key)
        if last is not None and now - last < self.rules.cooldown_s:
            return  # same alert inside the cooldown: deduplicated
        self.last_fired[key] = now
        out.append(ev)

    def evaluate(self, tracks: list[Track], now: float) -> list[RuleEvent]:
        out: list[RuleEvent] = []
        live = {t.track_id for t in tracks}
        for zone in self.camera.zones:
            inside = [t for t in tracks if t.class_name in zone.classes and point_in_polygon(t.anchor, zone.polygon)]
            self.occupancy[zone.id] = len(inside)
            for t in inside:
                key = (zone.id, t.track_id)
                first = self.entered.setdefault(key, now)
                if zone.kind == "restricted" and first == now:
                    self._fire(RuleEvent("intrusion", self.camera.id, zone.id, t.track_id, t.class_name, t.confidence,
                                         {"zone": zone.name}), now, out)
                if zone.dwell_s is not None and now - first >= zone.dwell_s:
                    self._fire(RuleEvent("dwell", self.camera.id, zone.id, t.track_id, t.class_name, t.confidence,
                                         {"zone": zone.name, "seconds": round(now - first, 1)}), now, out)
            inside_ids = {t.track_id for t in inside}
            for key in [k for k in self.entered if k[0] == zone.id and (k[1] not in inside_ids or k[1] not in live)]:
                del self.entered[key]
            if zone.max_occupancy is not None and len(inside) > zone.max_occupancy:
                self._fire(RuleEvent("occupancy", self.camera.id, zone.id, None, None, None,
                                     {"zone": zone.name, "count": len(inside), "max": zone.max_occupancy}), now, out)

        for wire in self.camera.tripwires:
            for t in tracks:
                prev = t.previous_anchor
                if t.class_name not in wire.classes or prev is None:
                    continue
                d = crossing_direction(prev, t.anchor, wire.a, wire.b)
                if d == 0:
                    continue
                name = "left_to_right" if d > 0 else "right_to_left"
                if wire.direction in ("both", name):
                    self._fire(RuleEvent("line_crossing", self.camera.id, wire.id, t.track_id, t.class_name, t.confidence,
                                         {"line": wire.name, "direction": name}), now, out)
        return out

    def ppe_status(self) -> str:
        if self.ppe_active:
            return "active"
        return f"inactive: the loaded model has no {' / '.join(self.rules.ppe_classes)} classes"
