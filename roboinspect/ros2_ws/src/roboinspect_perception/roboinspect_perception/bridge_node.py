"""Dashboard bridge: ROS topics in, a small local HTTP API out (no rosbridge needed in the browser)."""

from __future__ import annotations

import json
import math
import os
import statistics
import threading
import time
from collections import deque

import cv2
import rclpy
import uvicorn
from cv_bridge import CvBridge
from fastapi import FastAPI, Response
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image, JointState
from std_msgs.msg import String

from .errors import match, yaw_error_deg


class Bridge(Node):
    def __init__(self) -> None:
        super().__init__("roboinspect_bridge")
        self.cv = CvBridge()
        self.jpg: bytes | None = None
        self.status: dict | None = None
        self.truth: dict = {"parts": []}
        self.joints: dict = {}
        self.picks: deque = deque(maxlen=30)
        self.lat: deque = deque(maxlen=300)
        self.sim_age: list[float] = []
        self.err_mm: deque = deque(maxlen=300)
        self.yaw_err: deque = deque(maxlen=300)
        self.decisions: deque = deque(maxlen=300)
        self.last_error: dict | None = None
        self.create_subscription(Image, "/camera", self.on_image, qos_profile_sensor_data)
        self.create_subscription(String, "/roboinspect/status", self.on_status, 10)
        self.create_subscription(String, "/roboinspect/ground_truth", lambda m: setattr(self, "truth", json.loads(m.data)), 10)
        self.create_subscription(String, "/roboinspect/picks", lambda m: self.picks.appendleft(json.loads(m.data)), 10)
        self.create_subscription(JointState, "/joint_states", self.on_joints, 10)

    def on_image(self, msg: Image) -> None:
        ok, buf = cv2.imencode(".jpg", self.cv.imgmsg_to_cv2(msg, "bgr8"), [cv2.IMWRITE_JPEG_QUALITY, 82])
        if ok:
            self.jpg = buf.tobytes()

    def on_joints(self, msg: JointState) -> None:
        self.joints = {n: round(p, 4) for n, p in zip(msg.name, msg.position)}

    def on_status(self, msg: String) -> None:
        s = json.loads(msg.data)
        self.status = s
        self.lat.append(s["receive_to_message_ms"])
        self.sim_age.append(s["sim_age_ms"])
        self.decisions.append(s["decision"])
        if s.get("target"):
            m = match(s["target"], self.truth.get("parts", []))
            if m:
                part, d = m
                est = s["target"]["yaw_deg"]
                ye = None if est is None else yaw_error_deg(est, math.degrees(part["yaw"]), part["class"])  # degrees in, degrees out
                self.err_mm.append(d * 1000)
                if ye is not None:
                    self.yaw_err.append(ye)
                self.last_error = {"part": part["name"], "class": part["class"], "position_mm": round(d * 1000, 1),
                                   "yaw_deg": None if ye is None else round(ye, 1)}

    def stats(self) -> dict:
        def q(x, p):
            s = sorted(x)
            return round(s[min(len(s) - 1, int(p / 100 * (len(s) - 1) + 0.5))], 1) if s else None
        n = len(self.decisions)
        return {"receive_to_message_ms_median": q(self.lat, 50), "receive_to_message_ms_p95": q(self.lat, 95),
                "sim_age_ms_median": q(self.sim_age, 50),
                "position_error_mm_median": q(self.err_mm, 50), "position_error_mm_p95": q(self.err_mm, 95),
                "yaw_error_deg_median": q(self.yaw_err, 50), "samples": len(self.err_mm),
                "pick_rate": round(sum(d == "pick" for d in self.decisions) / n, 3) if n else None,
                "no_action_rate": round(sum(d == "no-action" for d in self.decisions) / n, 3) if n else None,
                "frames": self.status["frames"] if self.status else 0, "dropped": self.status["dropped"] if self.status else 0}


def make_api(node: Bridge) -> FastAPI:
    app = FastAPI(title="RoboInspect bridge")
    root = os.environ.get("REPO_ROOT", "/work")

    @app.get("/api/health")
    def health() -> dict:
        age = time.time() - node.status["t"] if node.status else None
        return {"status": "ok", "project": "roboinspect", "simulation": True, "perception_age_s": None if age is None else round(age, 1)}

    @app.get("/api/frame.jpg")
    def frame() -> Response:
        return Response(node.jpg or b"", media_type="image/jpeg", headers={"Cache-Control": "no-store"}, status_code=200 if node.jpg else 404)

    @app.get("/api/state")
    def state() -> dict:
        return {"status": node.status, "truth": node.truth, "joints": node.joints, "picks": list(node.picks)[:10],
                "last_error": node.last_error, "stats": node.stats()}

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        from edge_shared.benchmark.harness import load_records
        p = f"{root}/docs/benchmark-results/roboinspect"
        recs = load_records(p) if os.path.isdir(p) else []
        ev = f"{p}/evaluation_twin.json"
        return {"twin": [json.loads(r.model_dump_json()) for r in recs if r.is_desktop_twin],
                "device": [json.loads(r.model_dump_json()) for r in recs if not r.is_desktop_twin],
                "evaluation": json.load(open(ev)) if os.path.exists(ev) else None}

    @app.get("/api/stats")
    def stats() -> dict:
        return node.stats()

    return app


def main() -> None:
    rclpy.init()
    node = Bridge()
    threading.Thread(target=rclpy.spin, args=(node,), daemon=True).start()
    uvicorn.run(make_api(node), host="0.0.0.0", port=int(os.environ.get("BRIDGE_PORT", "8105")), log_level="warning")
