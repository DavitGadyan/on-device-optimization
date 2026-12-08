# RoboInspect: robot cell perception (simulation)

A camera above a conveyor finds parts, estimates their position and orientation, converts them into the robot's base frame with a documented calibration, and publishes ROS 2 messages. A MoveIt 2 pick-and-place on a simulated Panda consumes only targets that pass a safety gate; stale or uncertain perception leads to no action.

![cell](demo/01-cell.png)

| Part | Path | Notes |
|---|---|---|
| Simulation | `sim/worlds/conveyor.sdf`, `sim/calibration.yaml` | Gazebo Harmonic, headless software rendering; overhead camera 640 × 480, 60° HFOV, 1.0 m above the belt |
| Synthetic data | `ros2_ws/.../dataset_node.py` | random parts on the belt, exact oriented-box labels from the true poses projected through the camera model |
| Model | `training/train_obb.py` | YOLO11n-obb fine-tuned on the synthetic set on the CPU, exported to ONNX with a sidecar |
| Perception | `ros2_ws/.../perception_node.py` | ONNX Runtime; `vision_msgs/Detection2DArray`, `geometry_msgs/PoseStamped` in base_link; gate: age ≤ 500 ms, confidence ≥ 0.60, inside the reachable area |
| Robot | `ros2_ws/.../picker_node.py` | MoveIt 2 (pymoveit2) on mock hardware: approach, descend, lift, home |
| Ground truth | `ros2_ws/.../spawner_node.py` | new parts every few seconds; true poses published for the pick-point error |
| Dashboard | `dashboard/` + `bridge_node.py` | camera with oriented boxes, robot-frame axes and the pick target; decision and reason; joint states; error versus truth |

Isaac Sim needs an RTX GPU, so this uses Gazebo, the spec's named alternative. Geometry, gate and error functions are unit-tested without ROS (`ros2_ws/src/roboinspect_perception/test`).

## Run

```sh
bash roboinspect/run_pipeline.sh                      # synthetic dataset from Gazebo, CPU training, then the cell
python3 roboinspect/eval/record_cell.py --minutes 10  # records the running cell's statistics
pnpm --filter ./roboinspect/dashboard dev             # http://127.0.0.1:5105
```

## Results (simulation on this development machine)

Intel Core i5-1038NG7, Docker, Gazebo software rendering. Sources: `docs/benchmark-results/roboinspect/`.

| Measure | Result |
|---|---|
| Detector mAP50-95 / mAP50 (25 synthetic validation images, 66 parts) | 0.646 / 0.786 |
| Pick-point error vs true pose, median / p95 | 4.6 mm / 45.6 mm |
| Yaw error, median | 1.6° |
| Image received to pose published, median / p95 | 122 ms / 582 ms |
| Pick cycle, MoveIt 2 on mock hardware (median of 10) | 8.04 s |

- Training: 221 synthetic images, auto-labelled from the true part poses; Planned 1 h cap; training stopped after epoch 58 (50 min) when the Docker engine crashed. Metrics are the best checkpoint, validated again after the restart.
- Oriented boxes have no fixed width/height order, so the yaw follows the long side of the box.
- Image stamps are simulation time; the stale-frame gate and the picker use the simulation clock.

**Safety note:** this is a perception prototype in simulation, not a certified safety system. It does not replace safety-rated scanners, interlocks, emergency stops or certified robot safety functions.
