#!/usr/bin/env bash
# RoboInspect end to end: synthetic data from the simulator, CPU training, then the full cell.
set -euo pipefail
cd "$(dirname "$0")/.."
DC=foundation/scripts/dc
IMG=edge-portfolio/roboinspect:latest
COUNT="${COUNT:-500}"
HOURS="${HOURS:-1.0}"
if [ ! -f data/roboinspect/parts/parts.yaml ]; then
  # Gazebo + camera bridge + dataset node only.
  docker run --rm -v "$PWD":/work -w /work --shm-size 1g "$IMG" bash -c "
    (gz sim -s -r --headless-rendering roboinspect/sim/worlds/conveyor.sdf > /tmp/gz.log 2>&1 &) ;
    (ros2 run ros_gz_bridge parameter_bridge /camera@sensor_msgs/msg/Image[gz.msgs.Image /camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo > /tmp/bridge.log 2>&1 &) ;
    sleep 15 ; ros2 run roboinspect_perception dataset --ros-args -p count:=$COUNT"
fi
if [ ! -f artifacts/roboinspect/parts_obb_416_fp32.onnx ]; then
  $DC --profile tools run --rm -T toolchain python roboinspect/training/train_obb.py --hours "$HOURS"
fi
$DC --profile roboinspect up -d roboinspect-cell
