"""Pick-point and yaw error against the simulator's true part poses (pure functions, unit-tested)."""

from __future__ import annotations

import math

# Rotational symmetry of each part's footprint: a yaw error of 180 degrees on a bracket is no error at all.
SYMMETRY_DEG = {"bracket": 180.0, "block": 90.0, "cap": None}


def yaw_error_deg(est: float, true: float, kind: str) -> float | None:
    sym = SYMMETRY_DEG.get(kind)
    if sym is None:
        return None  # round part: yaw is undefined
    d = (est - true) % sym
    return min(d, sym - d)


def match(target: dict, truth: list[dict], max_dist_m: float = 0.06) -> tuple[dict, float] | None:
    same = [t for t in truth if t["class"] == target["class"]]
    if not same or target.get("xyz") is None:
        return None
    x, y = target["xyz"][0], target["xyz"][1]
    best = min(same, key=lambda t: math.hypot(t["x"] - x, t["y"] - y))
    d = math.hypot(best["x"] - x, best["y"] - y)
    return (best, d) if d <= max_dist_m else None
