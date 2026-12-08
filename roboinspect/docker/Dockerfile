# RoboInspect simulation: ROS 2 Jazzy, Gazebo Harmonic (headless, software rendering), MoveIt 2 with the Panda on
# mock hardware. No GPU on the dev machine, so Isaac Sim is replaced by Gazebo (the spec's named alternative).
FROM osrf/ros:jazzy-desktop
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-jazzy-ros-gz ros-jazzy-moveit ros-jazzy-moveit-resources-panda-moveit-config ros-jazzy-vision-msgs \
      ros-jazzy-cv-bridge ros-jazzy-ros2-controllers ros-jazzy-joint-trajectory-controller python3-pip python3-opencv git mesa-utils libegl1 && rm -rf /var/lib/apt/lists/*
RUN pip install --break-system-packages "onnxruntime==1.20.1" "fastapi>=0.115" "uvicorn>=0.32" "pydantic>=2.8" psutil
# pymoveit2 is a colcon (ament_cmake_python) package, not a pip package: build it into its own overlay.
RUN git clone --depth 1 --branch 5.1.0 https://github.com/AndrejOrsula/pymoveit2.git /opt/pm2_ws/src/pymoveit2 \
    && . /opt/ros/jazzy/setup.sh && cd /opt/pm2_ws && colcon build --merge-install --install-base /opt/pm2 \
    && rm -rf /opt/pm2_ws/build /opt/pm2_ws/log
WORKDIR /work
ENV PYTHONPATH=/work/foundation/shared:/work/roboinspect/ros2_ws/src/roboinspect_perception \
    REPO_ROOT=/work GZ_SIM_RESOURCE_PATH=/work/roboinspect/sim LIBGL_ALWAYS_SOFTWARE=1 PYTHONUNBUFFERED=1
COPY roboinspect/docker/entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
