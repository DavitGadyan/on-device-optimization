#!/bin/bash
# Build the workspace from the mounted source on start, then run the given command in the ROS environment.
set -e
source /opt/ros/jazzy/setup.bash
source /opt/pm2/setup.bash  # pymoveit2 overlay
if [ -d /work/roboinspect/ros2_ws/src ]; then
  cd /work/roboinspect/ros2_ws
  colcon build --symlink-install --build-base /tmp/rb/build --install-base /tmp/rb/install >/tmp/colcon.log 2>&1 || { cat /tmp/colcon.log; exit 1; }
  source /tmp/rb/install/setup.bash
  cd /work
fi
exec "$@"
