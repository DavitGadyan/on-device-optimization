"""MoveIt 2 pick on the simulated Panda: consumes gated pick targets only. Perception never drives the arm directly.

Sequence per target: approach 15 cm above, descend to 2 cm above the part, close the gripper (simulated), lift, and go
home. One target at a time; new targets arriving mid-motion are ignored, and a target older than 1 s is refused.
"""

from __future__ import annotations

import json
import math
import time

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String

HOME = [0.0, -0.785, 0.0, -2.356, 0.0, 1.571, 0.785]


class Picker(Node):
    def __init__(self) -> None:
        super().__init__("roboinspect_picker")
        from pymoveit2 import MoveIt2

        cb = ReentrantCallbackGroup()
        self.arm = MoveIt2(node=self, joint_names=[f"panda_joint{i}" for i in range(1, 8)], base_link_name="panda_link0",
                           end_effector_name="panda_hand", group_name="panda_arm", callback_group=cb)
        self.arm.max_velocity, self.arm.max_acceleration = 0.4, 0.4
        self.busy = False
        self.log = self.create_publisher(String, "/roboinspect/picks", 10)
        self.create_subscription(PoseStamped, "/roboinspect/pick_target", self.on_target, 10, callback_group=cb)

    def on_target(self, msg: PoseStamped) -> None:
        if self.busy:
            return
        age = self.get_clock().now().nanoseconds * 1e-9 - (msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9)
        if age > 1.0:
            return
        self.busy = True
        t0 = time.time()
        p = msg.pose.position
        yaw = 2 * math.atan2(msg.pose.orientation.z, msg.pose.orientation.w)
        # Gripper pointing down and turned to the part: Rz(yaw - 45 deg) * Rx(180 deg). The Panda hand sits 45 degrees
        # from the flange. With t = (yaw - pi/4) / 2 the product is (x, y, z, w) = (cos t, sin t, 0, 0).
        t = (yaw - math.pi / 4) / 2
        quat = [math.cos(t), math.sin(t), 0.0, 0.0]
        ok = True
        for z in (p.z + 0.15, p.z + 0.02, p.z + 0.15):
            self.arm.move_to_pose(position=[p.x, p.y, z], quat_xyzw=quat, frame_id="panda_link0")
            ok = ok and bool(self.arm.wait_until_executed())
        self.arm.move_to_configuration(HOME)
        ok = ok and bool(self.arm.wait_until_executed())
        self.log.publish(String(data=json.dumps({"t": t0, "target": [round(p.x, 4), round(p.y, 4), round(p.z, 4)],
                                                 "yaw_deg": round(math.degrees(yaw), 1), "ok": ok,
                                                 "cycle_s": round(time.time() - t0, 2)})))
        self.busy = False


def main() -> None:
    rclpy.init()
    node = Picker()
    ex = MultiThreadedExecutor(2)
    ex.add_node(node)
    ex.spin()
