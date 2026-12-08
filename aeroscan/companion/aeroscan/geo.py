"""Survey geometry: lawnmower plan, telemetry interpolation, and pixel-to-ground geotagging.

Frames: local NED in metres (north, east, down) relative to the home point; body FRD; camera looking straight down
from the body (nadir mount): image right = body right (east at yaw 0), image down = body backward (south at yaw 0).
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass

import numpy as np


def lawnmower(width_m: float, height_m: float, spacing_m: float, alt_m: float, origin_ne: tuple[float, float] = (0.0, 0.0)) -> list[tuple[float, float, float]]:
    """Back-and-forth legs along north, stepping east by `spacing_m`. Returns (north, east, up) waypoints."""
    n0, e0 = origin_ne
    legs = max(1, int(math.ceil(width_m / spacing_m)) + 1)
    pts = []
    for i in range(legs):
        e = e0 + min(i * spacing_m, width_m)
        a, b = (n0, n0 + height_m) if i % 2 == 0 else (n0 + height_m, n0)
        pts += [(a, e, alt_m), (b, e, alt_m)]
    return pts


@dataclass
class Pose:
    t: float  # seconds, vehicle clock (monotonic, shared with the camera timestamps)
    n: float
    e: float
    d: float  # down, so altitude above home = -d
    q: tuple[float, float, float, float]  # attitude quaternion (w, x, y, z), body FRD -> NED


def slerp(q0, q1, f: float):
    q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
    dot = float(np.dot(q0, q1))
    if dot < 0:
        q1, dot = -q1, -dot
    if dot > 0.9995:
        q = q0 + f * (q1 - q0)
        return tuple(q / np.linalg.norm(q))
    th = math.acos(dot)
    q = (math.sin((1 - f) * th) * q0 + math.sin(f * th) * q1) / math.sin(th)
    return tuple(q)


class TelemetryBuffer:
    """Keeps recent poses; `at(t)` interpolates the pose at a frame's timestamp, which is what geotagging needs."""

    def __init__(self, keep_s: float = 10.0) -> None:
        self.keep_s = keep_s
        self.poses: list[Pose] = []

    def add(self, p: Pose) -> None:
        self.poses.append(p)
        while self.poses and self.poses[0].t < p.t - self.keep_s:
            self.poses.pop(0)

    def at(self, t: float) -> Pose | None:
        if not self.poses or t < self.poses[0].t or t > self.poses[-1].t + 0.2:
            return None  # no extrapolation beyond 200 ms: an old pose would place the detection wrongly
        i = bisect.bisect_left([p.t for p in self.poses], t)
        if i == 0:
            return self.poses[0]
        if i >= len(self.poses):
            return self.poses[-1]
        a, b = self.poses[i - 1], self.poses[i]
        f = (t - a.t) / (b.t - a.t) if b.t > a.t else 0.0
        lerp = lambda x, y: x + f * (y - x)  # noqa: E731
        return Pose(t, lerp(a.n, b.n), lerp(a.e, b.e), lerp(a.d, b.d), slerp(a.q, b.q, f))


def quat_to_R(q) -> np.ndarray:
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def yaw_quat(yaw: float, roll: float = 0.0, pitch: float = 0.0):
    cy, sy, cp, sp, cr, sr = math.cos(yaw / 2), math.sin(yaw / 2), math.cos(pitch / 2), math.sin(pitch / 2), math.cos(roll / 2), math.sin(roll / 2)
    return (cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy)


# Camera optical frame (x right, y down in the image, z out of the lens) to body FRD for a nadir camera:
# optical z = body down, optical x = body right, optical y = body backward.
R_BODY_CAM = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])


@dataclass(frozen=True)
class Camera:
    width: int
    height: int
    hfov_rad: float

    @property
    def f(self) -> float:
        return self.width / (2 * math.tan(self.hfov_rad / 2))


def pixel_to_ground(u: float, v: float, cam: Camera, pose: Pose, ground_down_m: float = 0.0) -> tuple[float, float] | None:
    """North/east of the ground point (plane d = ground_down_m) seen at pixel (u, v)."""
    ray_cam = np.array([(u - cam.width / 2) / cam.f, (v - cam.height / 2) / cam.f, 1.0])
    ray_ned = quat_to_R(pose.q) @ (R_BODY_CAM @ ray_cam)
    if ray_ned[2] <= 1e-6:
        return None  # looking at or above the horizon
    s = (ground_down_m - pose.d) / ray_ned[2]
    return (pose.n + s * ray_ned[0], pose.e + s * ray_ned[1])


def ground_to_pixel(n: float, e: float, cam: Camera, pose: Pose, ground_down_m: float = 0.0) -> tuple[float, float] | None:
    p = np.array([n - pose.n, e - pose.e, ground_down_m - pose.d])
    pc = R_BODY_CAM.T @ (quat_to_R(pose.q).T @ p)
    if pc[2] <= 0:
        return None
    return cam.f * pc[0] / pc[2] + cam.width / 2, cam.f * pc[1] / pc[2] + cam.height / 2
