"""Puts a new random batch of parts on the belt every few seconds (the "conveyor"), and publishes their true poses.

The true poses give the pick-point error in millimetres: perception never sees them.
"""

from __future__ import annotations

import json
import math
import random
import subprocess

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from .parts import PARTS, sdf

WORLD = "cell"


def gz_service(service: str, reqtype: str, reptype: str, req: str) -> bool:
    r = subprocess.run(["gz", "service", "-s", f"/world/{WORLD}/{service}", "--reqtype", reqtype, "--reptype", reptype,
                        "--timeout", "10000", "--req", req], capture_output=True, text=True)
    return r.returncode == 0 and "true" in r.stdout


class Spawner(Node):
    def __init__(self) -> None:
        super().__init__("roboinspect_spawner")
        self.declare_parameter("period_s", 6.0)
        self.declare_parameter("seed", 2026)
        self.rng = random.Random(self.get_parameter("seed").value)
        self.pub = self.create_publisher(String, "/roboinspect/ground_truth", 10)
        self.names: list[str] = []
        self.batch = 0
        self.truth: list[dict] = []
        self.create_timer(self.get_parameter("period_s").value, self.step)
        self.create_timer(0.5, lambda: self.pub.publish(String(data=json.dumps({"batch": self.batch, "parts": self.truth}))))
        self.step()

    def step(self) -> None:
        # Under load a gz service call can time out although Gazebo still carries it out. So every name we tried to
        # create is removed, and a failed remove is tried again next step; otherwise parts pile up on the belt.
        self.names = [n for n in self.names
                      if not gz_service("remove", "gz.msgs.Entity", "gz.msgs.Boolean", f'name: "{n}" type: MODEL')]
        self.truth = []
        self.batch += 1
        placed: list[tuple[float, float]] = []
        for i in range(self.rng.randint(1, 3)):
            kind = self.rng.choice(list(PARTS))
            for _ in range(20):  # keep parts apart so they never touch
                x, y = self.rng.uniform(0.32, 0.68), self.rng.uniform(-0.17, 0.17)
                if all(math.hypot(x - a, y - b) > 0.12 for a, b in placed):
                    break
            yaw = self.rng.uniform(-math.pi, math.pi)
            name = f"part_{self.batch}_{i}"
            xml = sdf(name, kind, x, y, yaw).replace('"', '\\"')
            self.names.append(name)
            if gz_service("create", "gz.msgs.EntityFactory", "gz.msgs.Boolean", f'sdf: "{xml}"'):
                placed.append((x, y))
                self.truth.append({"name": name, "class": kind, "x": x, "y": y, "yaw": yaw})


def main() -> None:
    rclpy.init()
    rclpy.spin(Spawner())
