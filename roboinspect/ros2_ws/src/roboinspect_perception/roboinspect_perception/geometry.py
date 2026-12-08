"""Image to robot frame, without ROS, so it is unit-tested.

The camera looks down at the conveyor. A detection's centre pixel (u, v) is back-projected through the pinhole model
and intersected with the conveyor plane z = plane_z in the robot base frame. Orientation comes from the oriented box
angle, mapped through the same transform. All lengths in metres, angles in radians.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Intrinsics:
    fx: float
    fy: float
    cx: float
    cy: float
    width: int
    height: int

    @classmethod
    def from_fov(cls, width: int, height: int, hfov_rad: float) -> Intrinsics:
        fx = width / (2 * np.tan(hfov_rad / 2))
        return cls(fx, fx, width / 2, height / 2, width, height)


@dataclass(frozen=True)
class Extrinsics:
    """Camera pose in the base frame: R (3x3, camera->base) and t (camera origin in base)."""

    R: np.ndarray
    t: np.ndarray

    @classmethod
    def looking_down(cls, x: float, y: float, z: float, yaw: float = 0.0) -> Extrinsics:
        # Optical frame: z forward (down to the belt), x right, y down in the image.
        c, s = np.cos(yaw), np.sin(yaw)
        down = np.array([[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])  # optical -> base when yaw = 0
        rz = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        return cls(rz @ down, np.array([x, y, z]))


def pixel_to_plane(u: float, v: float, K: Intrinsics, E: Extrinsics, plane_z: float) -> np.ndarray | None:
    """3-D point on the plane z = plane_z (base frame) seen at pixel (u, v); None if the ray misses the plane."""
    ray_cam = np.array([(u - K.cx) / K.fx, (v - K.cy) / K.fy, 1.0])
    ray = E.R @ ray_cam
    if abs(ray[2]) < 1e-9:
        return None
    s = (plane_z - E.t[2]) / ray[2]
    if s <= 0:
        return None
    return E.t + s * ray


def plane_to_pixel(p: np.ndarray, K: Intrinsics, E: Extrinsics) -> tuple[float, float]:
    pc = E.R.T @ (np.asarray(p) - E.t)
    return K.fx * pc[0] / pc[2] + K.cx, K.fy * pc[1] / pc[2] + K.cy


def image_angle_to_yaw(u: float, v: float, angle: float, K: Intrinsics, E: Extrinsics, plane_z: float) -> float | None:
    """Yaw in the base frame of a direction drawn at `angle` (image radians, x right, y down) from pixel (u, v)."""
    a = pixel_to_plane(u, v, K, E, plane_z)
    b = pixel_to_plane(u + 20 * np.cos(angle), v + 20 * np.sin(angle), K, E, plane_z)
    if a is None or b is None:
        return None
    return float(np.arctan2(b[1] - a[1], b[0] - a[0]))


@dataclass
class Gate:
    """Perception is advisory: the robot gets a pick target only when the detection is fresh and confident."""

    min_confidence: float = 0.6
    max_age_s: float = 0.5
    workspace: tuple[float, float, float, float] = (0.25, -0.35, 0.75, 0.35)  # x_min, y_min, x_max, y_max in base

    def check(self, confidence: float, age_s: float, xy: tuple[float, float] | None) -> tuple[bool, str]:
        if xy is None:
            return False, "no-action: pixel does not map to the conveyor plane"
        if age_s > self.max_age_s:
            return False, f"no-action: detection is stale ({age_s * 1000:.0f} ms old, limit {self.max_age_s * 1000:.0f} ms)"
        if confidence < self.min_confidence:
            return False, f"no-action: confidence {confidence:.2f} below {self.min_confidence:.2f}"
        x0, y0, x1, y1 = self.workspace
        if not (x0 <= xy[0] <= x1 and y0 <= xy[1] <= y1):
            return False, "no-action: target outside the robot workspace"
        return True, "pick"
