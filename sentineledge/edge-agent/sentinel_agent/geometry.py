"""Plane geometry for zones and tripwires. Coordinates are normalised to the frame (0..1)."""

from __future__ import annotations

Point = tuple[float, float]


def point_in_polygon(p: Point, polygon: list[Point]) -> bool:
    """Even-odd ray casting. Points exactly on an edge may fall either way; anchors rarely sit there."""
    x, y = p
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xc:
                inside = not inside
    return inside


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def crossing_direction(prev: Point, cur: Point, a: Point, b: Point) -> int:
    """+1 if the move prev->cur crosses segment a-b from its left side to its right side, -1 for right to left, 0 if no crossing.

    "Left" is the side where cross(a, b, p) > 0 (image coordinates, y down).
    """
    d1 = _cross(a, b, prev)
    d2 = _cross(a, b, cur)
    if d1 == 0 or d2 == 0 or (d1 > 0) == (d2 > 0):
        return 0
    d3 = _cross(prev, cur, a)
    d4 = _cross(prev, cur, b)
    if (d3 > 0) == (d4 > 0):
        return 0  # the move crosses the infinite line, not the segment
    return 1 if d1 > 0 else -1


def iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0
