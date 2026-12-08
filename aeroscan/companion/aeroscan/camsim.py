"""Simulated nadir camera over a photographed site.

The site photo is the ground plane (north up, a known size in metres). For a vehicle pose, the four image corners
are cast to the ground (geo.pixel_to_ground), mapped into the photo, and the photo is warped into a camera frame with
one homography. Camera and telemetry share the vehicle clock; `delay_s` renders the frame from the pose that many
seconds earlier, which is how a camera that is out of sync with telemetry behaves.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .geo import Camera, Pose, pixel_to_ground


@dataclass
class Site:
    image: np.ndarray
    gsd_m: float  # metres per photo pixel
    name: str

    @classmethod
    def load(cls, path: Path, width_m: float) -> Site:
        img = cv2.imread(str(path))
        if img is None:
            raise FileNotFoundError(path)
        return cls(img, width_m / img.shape[1], path.stem)

    @property
    def size_m(self) -> tuple[float, float]:
        h, w = self.image.shape[:2]
        return h * self.gsd_m, w * self.gsd_m  # north extent, east extent

    def ne_to_px(self, n: float, e: float) -> tuple[float, float]:
        """Home (0, 0) is the photo centre; east is +x, north is -y."""
        h, w = self.image.shape[:2]
        return w / 2 + e / self.gsd_m, h / 2 - n / self.gsd_m

    def px_to_ne(self, x: float, y: float) -> tuple[float, float]:
        h, w = self.image.shape[:2]
        return (h / 2 - y) * self.gsd_m, (x - w / 2) * self.gsd_m


def render(site: Site, cam: Camera, pose: Pose) -> np.ndarray | None:
    corners = [(0, 0), (cam.width, 0), (cam.width, cam.height), (0, cam.height)]
    ground = [pixel_to_ground(u, v, cam, pose) for u, v in corners]
    if any(g is None for g in ground):
        return None
    src = np.float32([site.ne_to_px(n, e) for n, e in ground])
    dst = np.float32(corners)
    H = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(site.image, H, (cam.width, cam.height), flags=cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=(70, 74, 70))
