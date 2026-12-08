"""Synthetic training data from the simulator: random parts, the camera image, and exact oriented-box labels.

Labels come from the true part poses projected through the same camera model the perception node uses, so there is
no hand labelling. Output: Ultralytics OBB format (class x1 y1 ... x4 y4, normalised) under data/roboinspect/parts/.
    ros2 run roboinspect_perception dataset --ros-args -p count:=800
"""

from __future__ import annotations

import math
import random
import time
from pathlib import Path

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image

from .geometry import Extrinsics, Intrinsics, plane_to_pixel
from .parts import BELT_Z, PARTS, sdf
from .spawner_node import gz_service

NAMES = list(PARTS)


def footprint(kind: str, x: float, y: float, yaw: float) -> np.ndarray:
    sx, sy, sz = PARTS[kind]["size"]
    if PARTS[kind]["shape"] == "cylinder":
        sy, yaw = sx, 0.0  # round part: an axis-aligned square box
    c, s = math.cos(yaw), math.sin(yaw)
    corners = [(+sx / 2, +sy / 2), (-sx / 2, +sy / 2), (-sx / 2, -sy / 2), (+sx / 2, -sy / 2)]
    return np.array([[x + c * a - s * b, y + s * a + c * b, BELT_Z + sz] for a, b in corners])


class Dataset(Node):
    def __init__(self) -> None:
        super().__init__("roboinspect_dataset")
        self.declare_parameter("count", 800)
        self.declare_parameter("out", "data/roboinspect/parts")
        self.declare_parameter("seed", 7)
        self.out = Path(self.get_parameter("out").value)
        self.rng = random.Random(self.get_parameter("seed").value)
        self.K = None
        self.E = Extrinsics.looking_down(0.5, 0.0, 1.40, 0.0)
        self.img = None
        self.cv = CvBridge()
        self.create_subscription(CameraInfo, "/camera_info", lambda m: setattr(self, "K", Intrinsics(m.k[0], m.k[4], m.k[2], m.k[5], m.width, m.height)), 10)
        self.create_subscription(Image, "/camera", lambda m: setattr(self, "img", (time.time(), m)), qos_profile_sensor_data)

    def run(self) -> None:
        n = self.get_parameter("count").value
        names: list[str] = []
        for i in range(n):
            split = "val" if i % 10 == 0 else "train"
            for d in ("images", "labels"):
                (self.out / d / split).mkdir(parents=True, exist_ok=True)
            for nm in names:
                gz_service("remove", "gz.msgs.Entity", "gz.msgs.Boolean", f'name: "{nm}" type: MODEL')
            names, labels, placed = [], [], []
            for j in range(self.rng.randint(1, 4)):
                kind = self.rng.choice(NAMES)
                for _ in range(30):
                    x, y = self.rng.uniform(0.25, 0.75), self.rng.uniform(-0.2, 0.2)
                    if all(math.hypot(x - a, y - b) > 0.11 for a, b in placed):
                        break
                yaw = self.rng.uniform(-math.pi, math.pi)
                nm = f"ds_{i}_{j}"
                if gz_service("create", "gz.msgs.EntityFactory", "gz.msgs.Boolean", 'sdf: "' + sdf(nm, kind, x, y, yaw).replace('"', '\\"') + '"'):
                    names.append(nm)
                    placed.append((x, y))
                    labels.append((NAMES.index(kind), footprint(kind, x, y, yaw)))
            t_spawn = time.time()
            while (self.img is None or self.img[0] < t_spawn + 0.4 or self.K is None) and rclpy.ok():
                rclpy.spin_once(self, timeout_sec=0.1)
            frame = self.cv.imgmsg_to_cv2(self.img[1], "bgr8")
            # Lighting jitter so the model does not learn one exposure.
            frame = np.clip(frame.astype(np.float32) * self.rng.uniform(0.8, 1.2) + self.rng.uniform(-15, 15), 0, 255).astype(np.uint8)
            stem = f"{i:05d}"
            cv2.imwrite(str(self.out / "images" / split / f"{stem}.jpg"), frame)
            lines = []
            for cls, pts in labels:
                px = [plane_to_pixel(p, self.K, self.E) for p in pts]
                lines.append(f"{cls} " + " ".join(f"{u / self.K.width:.6f} {v / self.K.height:.6f}" for u, v in px))
            (self.out / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
            if i % 50 == 0:
                self.get_logger().info(f"{i}/{n}")
        (self.out / "parts.yaml").write_text(f"path: {self.out.resolve()}\ntrain: images/train\nval: images/val\nnames:\n"
                                             + "".join(f"  {k}: {v}\n" for k, v in enumerate(NAMES)))


def main() -> None:
    rclpy.init()
    node = Dataset()
    node.run()
    rclpy.shutdown()
