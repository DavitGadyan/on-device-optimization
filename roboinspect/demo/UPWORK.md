# RoboInspect: Upwork portfolio item

## Title

ROS 2 Robot Vision: Oriented Part Detection and MoveIt 2 Picking

## Project description

Robot-cell perception in simulation: ROS 2 Jazzy, Gazebo and a MoveIt 2 Panda arm. An oriented-box detector (YOLO11n-obb, ONNX Runtime) finds parts on a conveyor. Calibrated geometry turns each detection into a pick pose in the robot frame. A safety gate sends nothing when a result is stale, unsure or out of reach. The model was trained only on synthetic images, auto-labelled from the simulator. Pick-point error against the true pose: 4.6 mm median.

## Longer description (case study)

- **Constraint:** a pick point in robot coordinates from one overhead camera, never stale or guessed, with no hand labelling.
- **Design:** Gazebo renders the cell. A dataset node spawns random parts and writes exact oriented-box labels from their true poses. Perception publishes `vision_msgs/Detection2DArray` and a `PoseStamped` in `base_link`, using the camera intrinsics and a documented extrinsic calibration. The gate checks age (simulation clock), confidence and workspace; MoveIt 2 plans and executes the pick on mock hardware.
- **Measured** (development machine, Intel Core i5-1038NG7, Docker, software rendering; `docs/benchmark-results/roboinspect/`):

  | Measure | Result |
  |---|---|
  | Detector mAP50-95 / mAP50 (25 synthetic validation images) | 0.646 / 0.786 |
  | Pick-point error vs true pose, median / p95 | 4.6 mm / 45.6 mm |
  | Yaw error, median | 1.6° |
  | Image received to pose published, median | 122 ms |
  | Pick cycle (MoveIt 2, mock hardware), median of 10 | 8.04 s |

- **Findings:** Oriented boxes have a 90° width/height ambiguity, so the yaw must follow the long side; before that fix, bracket yaw came out a quarter turn off. Image stamps are simulation time, so the stale-frame gate must use the simulation clock.
- **Limits:** simulation only, trained on 221 synthetic images (training stopped after 58 epochs). Real lighting and parts need real images. Not a safety system: perception is advisory, and the robot receives nothing when perception is unsure.

## Skills / tags

ROS 2, Robotics, Computer Vision, Object Detection, YOLO, MoveIt, Gazebo, Synthetic Data, ONNX Runtime, Python, Docker, React, Edge AI

## Files

| File | Use |
|---|---|
| `roboinspect-cell.mp4` | 60 s: the simulated cell, oriented detections, the pick decision, the arm moving, accuracy and calibration |
| `01-cell.png` | Thumbnail: camera with detections and robot axes, decision, arm state, pipeline strip |
| `02-accuracy-gate.png` | Detector mAP, pick-point and yaw error, safety-gate rules |
| `03-frames-calibration.png` | Robot frame, camera model, extrinsic calibration, ROS messages |
| `04-decision.png` | Decision card with the target pose in the robot frame |
