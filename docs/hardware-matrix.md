# Hardware matrix

What each project targets, which runtime it uses there, and what has actually been run. Software versions are filled in from the device at first deployment; none are assumed here.

| Project | Target | Runtime | Acceleration | Status |
|---|---|---|---|---|
| PocketVision | Android phone (model to be recorded) | LiteRT (TensorFlow Lite) | CPU, GPU delegate, NNAPI where the device offers them | not yet deployed |
| PocketVision twin | Intel Mac, Docker linux/amd64 | LiteRT (Python) | CPU (XNNPACK) | running |
| SentinelEdge | NVIDIA Jetson Orin Nano | TensorRT | GPU, FP16 and INT8 | not yet deployed |
| SentinelEdge | Raspberry Pi 4 | NCNN | CPU (NEON) | not yet deployed |
| EdgeVoice | Snapdragon Android phone, or Qualcomm AI Hub hosted device | ONNX Runtime + QNN EP | HTP/NPU where operators are supported | not started |
| LocalPilot | Intel Mac (CPU), Jetson Orin Nano | llama.cpp | CPU; CUDA on Jetson | not started |
| RoboInspect | Simulation (ROS 2 + Gazebo in Docker); Jetson for inference benchmark | ONNX Runtime, TensorRT | CPU; GPU on Jetson | not started |
| AeroScan | Simulation (PX4 SITL in Docker); Jetson for inference benchmark | ONNX Runtime, TensorRT | CPU; GPU on Jetson | not started |

## Constraints that shaped the choices

- **Development machine is an Intel Mac.** Current PyTorch, TensorFlow and several runtime wheels are not published for Intel macOS, so export, evaluation and twin backends run in linux/amd64 containers. Apple MLX is Apple Silicon only and is not part of LocalPilot here.
- **Containers cannot reach the host camera or microphone**, so twin UIs capture in the browser and stream to the backend.
- **TensorRT engines are tied to the exact GPU, TensorRT and JetPack they were built with.** They are built on the Jetson from the ONNX file, not exported here.
- **Raspberry Pi 4 has no general-purpose NPU.** NCNN on CPU is the deployment; no external accelerator is assumed.
- **Isaac Sim needs an RTX GPU.** RoboInspect uses Gazebo, the specification's named alternative.
- **QNN acceleration depends on SoC, OS, driver and SDK versions.** A successful ONNX export proves nothing about NPU execution; EdgeVoice records operator placement and CPU fallback.

## To record at first deployment

For each device: exact model, SoC, RAM, OS build, runtime and SDK versions (JetPack, CUDA, TensorRT; Raspberry Pi OS and kernel; Android build and delegate availability), power mode and cooling. These go into the benchmark records themselves and into the deployment guide for that project.
