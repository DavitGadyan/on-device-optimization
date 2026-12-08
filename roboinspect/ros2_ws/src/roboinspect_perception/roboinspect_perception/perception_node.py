"""ROS 2 perception node: camera -> oriented detections -> pick targets in base_link, gated for safety.

Publishes
  /roboinspect/detections   vision_msgs/Detection2DArray   (image frame, every processed frame)
  /roboinspect/pick_target  geometry_msgs/PoseStamped      (base_link, only when the gate passes)
  /roboinspect/status       std_msgs/String (JSON)         (latency, decision, reason; read by the dashboard)
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import rclpy
from cv_bridge import CvBridge
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import CameraInfo, Image
from std_msgs.msg import String
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose

from .geometry import Extrinsics, Gate, Intrinsics, image_angle_to_yaw, pixel_to_plane
from .obb import ObbDetector

NAMES = ["bracket", "cap", "block"]
BELT_TOP_Z = 0.40


class Perception(Node):
    def __init__(self) -> None:
        super().__init__("roboinspect_perception")
        self.declare_parameter("model", "artifacts/roboinspect/parts_obb_416_fp32.onnx")
        self.declare_parameter("min_confidence", 0.6)
        self.declare_parameter("max_age_s", 0.5)
        self.declare_parameter("camera_pose", [0.5, 0.0, 1.40, 0.0])  # x, y, z, yaw from the extrinsic calibration
        model = self.get_parameter("model").value
        self.det = ObbDetector(model, NAMES)
        self.model_version = Path(model).name
        x, y, z, yaw = self.get_parameter("camera_pose").value
        self.E = Extrinsics.looking_down(x, y, z, yaw)
        self.K: Intrinsics | None = None
        self.gate = Gate(self.get_parameter("min_confidence").value, self.get_parameter("max_age_s").value)
        self.bridge = CvBridge()
        self.pub_det = self.create_publisher(Detection2DArray, "/roboinspect/detections", 10)
        self.pub_pick = self.create_publisher(PoseStamped, "/roboinspect/pick_target", 10)
        self.pub_status = self.create_publisher(String, "/roboinspect/status", 10)
        self.create_subscription(CameraInfo, "/camera_info", self.on_info, 10)
        self.create_subscription(Image, "/camera", self.on_image, qos_profile_sensor_data)
        self.frames = self.dropped = 0
        self.busy = False

    def on_info(self, msg: CameraInfo) -> None:
        k = msg.k
        self.K = Intrinsics(k[0], k[4], k[2], k[5], msg.width, msg.height)

    def on_image(self, msg: Image) -> None:
        if self.busy:
            self.dropped += 1
            return
        if self.K is None:
            return
        self.busy = True
        try:
            self.process(msg)
        finally:
            self.busy = False

    def process(self, msg: Image) -> None:
        t_recv = time.time()
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        bgr = self.bridge.imgmsg_to_cv2(msg, "bgr8")
        t0 = time.perf_counter()
        dets = self.det.detect(bgr, conf=0.3)
        infer_ms = (time.perf_counter() - t0) * 1000
        arr = Detection2DArray(header=msg.header)
        targets = []
        for d in dets:
            m = Detection2D(header=msg.header)
            m.bbox.center.position.x, m.bbox.center.position.y, m.bbox.center.theta = d.cx, d.cy, d.angle
            m.bbox.size_x, m.bbox.size_y = d.w, d.h
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id, hyp.hypothesis.score = d.class_name, d.confidence
            m.results.append(hyp)
            arr.detections.append(m)
            p = pixel_to_plane(d.cx, d.cy, self.K, self.E, BELT_TOP_Z)
            # OBB width/height have no fixed order (90 degree ambiguity): the yaw follows the long side.
            long_axis = d.angle if d.w >= d.h else d.angle + math.pi / 2
            yaw = image_angle_to_yaw(d.cx, d.cy, long_axis, self.K, self.E, BELT_TOP_Z)
            targets.append((d, p, yaw))
        self.pub_det.publish(arr)
        now = self.get_clock().now().nanoseconds * 1e-9
        age = max(0.0, now - stamp)
        decision, reason, chosen = "idle", "no parts in view", None
        if targets:
            d, p, yaw = max(targets, key=lambda t: t[0].confidence)
            ok, reason = self.gate.check(d.confidence, age, None if p is None else (float(p[0]), float(p[1])))
            decision = "pick" if ok else "no-action"
            if ok:
                pose = PoseStamped()
                pose.header.frame_id, pose.header.stamp = "base_link", msg.header.stamp
                pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = float(p[0]), float(p[1]), float(p[2])
                pose.pose.orientation.z, pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
                self.pub_pick.publish(pose)
            chosen = {"class": d.class_name, "confidence": round(d.confidence, 3),
                      "xyz": None if p is None else [round(float(v), 4) for v in p], "yaw_deg": None if yaw is None else round(math.degrees(yaw), 1)}
        self.frames += 1
        # Two clocks: the image stamp is simulation time (use_sim_time), processing time is wall time.
        status = {"t": t_recv, "receive_to_message_ms": round((time.time() - t_recv) * 1000, 1), "sim_age_ms": round(age * 1000, 1),
                  "inference_ms": round(infer_ms, 1),
                  "age_ms": round(age * 1000, 1), "frames": self.frames, "dropped": self.dropped, "decision": decision,
                  "reason": reason, "target": chosen, "model_version": self.model_version, "calibration": "sim/calibration.yaml",
                  "detections": [{"class": d.class_name, "confidence": round(d.confidence, 3), "cx": round(d.cx, 1), "cy": round(d.cy, 1),
                                  "w": round(d.w, 1), "h": round(d.h, 1), "angle": round(d.angle, 4)} for d in dets]}
        self.pub_status.publish(String(data=json.dumps(status)))


def main() -> None:
    rclpy.init()
    node = Perception()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()
