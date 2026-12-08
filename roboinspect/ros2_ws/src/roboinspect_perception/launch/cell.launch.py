"""The whole simulated cell: Gazebo (headless), camera bridge, MoveIt 2 Panda (mock hardware), perception, spawner,
picker and the dashboard bridge. `perception_only:=true` skips MoveIt for the dataset and latency runs."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.conditions import UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    perception_only = LaunchConfiguration("perception_only")
    model = LaunchConfiguration("model")
    return LaunchDescription([
        DeclareLaunchArgument("perception_only", default_value="false"),
        DeclareLaunchArgument("model", default_value="artifacts/roboinspect/parts_obb_416_fp32.onnx"),
        ExecuteProcess(cmd=["gz", "sim", "-s", "-r", "--headless-rendering", "/work/roboinspect/sim/worlds/conveyor.sdf"], output="log"),
        Node(package="ros_gz_bridge", executable="parameter_bridge", output="log",
             arguments=["/camera@sensor_msgs/msg/Image[gz.msgs.Image", "/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo",
                        "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"]),  # image stamps are simulation time
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(PathJoinSubstitution([FindPackageShare("moveit_resources_panda_moveit_config"), "launch", "demo.launch.py"])),
            launch_arguments={"use_rviz": "false"}.items(), condition=UnlessCondition(perception_only)),
        Node(package="roboinspect_perception", executable="perception", output="screen", parameters=[{"model": model, "use_sim_time": True}]),
        Node(package="roboinspect_perception", executable="spawner", output="screen"),
        Node(package="roboinspect_perception", executable="picker", output="screen", parameters=[{"use_sim_time": True}],
             condition=UnlessCondition(perception_only)),
        Node(package="roboinspect_perception", executable="bridge", output="screen"),
    ])
