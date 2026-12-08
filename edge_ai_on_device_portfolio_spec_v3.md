# Edge AI Portfolio --- On-Device ML Deployment Specification

**Document type:** Engineering / implementation specification\
**Purpose:** Build three production-style portfolio projects
demonstrating end-to-end on-device ML deployment, model optimization,
hardware acceleration, and customer-facing integration.\
**Target profile:** Forward Deployed Engineer / Edge ML Engineer /
On-Device AI Engineer\
**Primary themes:** YOLO computer vision, offline speech AI, Android,
Qualcomm NPUs, NVIDIA Jetson, Raspberry Pi, quantization, benchmarking,
and robust device integration.

------------------------------------------------------------------------

## 1. Portfolio objectives

Build three independent but architecturally related projects that prove
the ability to take models from training or pretrained checkpoints
through conversion, optimization, device integration, testing, and
measurable deployment.

The portfolio must demonstrate that I can:

1.  Select an appropriate model and runtime for a specific hardware
    target.
2.  Export models into deployment formats rather than relying on PyTorch
    at runtime.
3.  Apply FP16 / INT8 quantization and measure the
    accuracy--latency--memory trade-off.
4.  Use hardware acceleration where available: GPU, NPU, DSP, or
    dedicated edge accelerator.
5.  Build a complete application around inference: camera/audio capture,
    preprocessing, postprocessing, event logic, UI/API, and telemetry.
6.  Operate fully offline, with no cloud dependency for core inference.
7.  Benchmark on actual target hardware and document reproducible
    results.
8.  Explain deployment constraints and trade-offs to a customer
    engineering team.

The projects should look like deployable product prototypes, not
isolated model notebooks.

## 2. Top five projects

  ------------------------------------------------------------------------------------
  \#             Project         Primary use case  Main           Core stack
                                                   deployment     
                                                   targets        
  -------------- --------------- ----------------- -------------- --------------------
  1              PocketVision    Detect and count  Android phone; YOLO26n / YOLO11n,
                 --- Mobile      products, tools,  optional iOS   LiteRT (TensorFlow
                 Visual          or components     build          Lite), Android
                 Inventory       using a phone                    Kotlin, CameraX
                 Assistant       camera, offline                  

  2              EdgeVoice ---   Offline speech    Qualcomm       Whisper-small/tiny
                 Offline Speech  recognition,      Snapdragon     or streaming ASR
                 Command &       voice commands,   Android        model, ONNX
                 Transcription   and optional      device;        Runtime + Qualcomm
                                 speech            Windows on     QNN, Android/Kotlin
                                 enhancement       Snapdragon     or C++

  3              SentinelEdge    Detect people,    Jetson Orin    YOLO26n/YOLO11n,
                 --- Industrial  vehicles, PPE,    Nano;          TensorRT on Jetson,
                 Safety &        restricted-zone   Raspberry Pi   NCNN on Pi 4,
                 Perimeter       entry, and        4; optional    OpenCV, Python/C++
                 Monitor         occupancy locally accelerator    
                                                   comparison     
  ------------------------------------------------------------------------------------

**Portfolio strategy:** These projects deliberately use different
runtimes. LiteRT demonstrates mainstream Android deployment; ONNX
Runtime with QNN demonstrates Qualcomm NPU deployment; TensorRT and NCNN
demonstrate embedded Linux deployment across different compute budgets.

------------------------------------------------------------------------

## 3. Project 1 --- PocketVision: Mobile Visual Inventory Assistant

### 3.1 Product concept

An Android application that uses the phone camera to recognize and count
objects in real time. Example modes:

-   Retail shelf audit: detect products and estimate facing/count.
-   Workshop inventory: identify tools and components.
-   Package inspection: detect parcels, labels, and damaged-package
    indicators if a suitable model is trained.
-   Offline object counter: user selects an object class and receives a
    running count.

The initial release should focus on one clear scenario, such as workshop
tool inventory, with a small custom dataset and a defined class list.

### 3.2 Target platform

-   Android 10+; choose a current mid-range Android device for baseline
    testing.
-   Kotlin application.
-   CameraX for camera capture and lifecycle handling.
-   Minimum target: real-time or near-real-time inference on CPU/GPU
    delegate.
-   Optional second device: Android phone with supported neural
    acceleration to compare delegates.

### 3.3 Model and inference stack

-   Model: YOLO26n or YOLO11n detection checkpoint.
-   Training/fine-tuning: PyTorch + Ultralytics.
-   Export target: LiteRT / TensorFlow Lite (`.tflite`).
-   Runtime: LiteRT / TensorFlow Lite Interpreter.
-   Acceleration: CPU first; GPU delegate where supported; NNAPI where
    supported by the device/runtime combination.
-   Android integration: Kotlin, CameraX, Android Studio.
-   Image pipeline: YUV camera frames → resize/letterbox → RGB
    conversion → normalization → inference → decode/NMS → overlay.
-   Optional alternative runtime experiment: NCNN Android build,
    comparing latency and APK/model footprint.

Do not assume every Android device exposes the same accelerator. Detect
supported delegates at runtime and retain a reliable CPU fallback.

### 3.4 Functional requirements

1.  Live camera preview with bounding boxes and class labels.
2.  Object count per class.
3.  Confidence threshold and class filter controls.
4.  Freeze frame and save an annotated image locally.
5.  Offline operation after installation; no network required for
    inference.
6.  Session summary: object counts, elapsed time, average inference
    latency, and model version.
7.  Model information screen showing input dimensions, precision, file
    size, and runtime delegate.
8.  Graceful handling of camera permission denial, rotation, app
    backgrounding, and low-memory conditions.

### 3.5 Model optimization experiments

Produce and compare:

-   FP32 baseline.
-   FP16 or reduced-precision runtime path where supported.
-   INT8 post-training quantized model using a representative
    calibration dataset.
-   Optional smaller input resolution (e.g. 320 vs 416 vs 640).
-   Optional model-size comparison: nano vs small model.

For every variant, report: - mAP50 and mAP50-95 on the same validation
split. - Model file size. - Median and p95 inference latency. -
End-to-end camera-to-overlay latency. - Peak memory / app memory where
measurable. - Sustained FPS after a 5--10 minute run. - Device
temperature or thermal-throttling observations where available.

### 3.6 Acceptance criteria

-   App installs and runs on a physical Android device.
-   Core inference works in airplane mode.
-   Model runs through LiteRT rather than loading PyTorch.
-   UI remains responsive during inference.
-   Benchmark report compares at least FP32 and INT8 or another
    supported optimized variant.
-   Include a screen recording showing live detection and the
    performance panel.

------------------------------------------------------------------------

## 4. Project 2 --- EdgeVoice: Offline Speech Command & Transcription

### 4.1 Product concept

An offline voice assistant component for hardware products. A user can
speak commands such as:

-   "Start recording."
-   "Show the last inspection."
-   "Count the boxes."
-   "Translate this sentence."
-   "Stop the process."

The system captures audio, performs local speech recognition, maps the
transcript to a small intent set, and executes a local action. Include a
transcription mode to demonstrate speech model integration independently
from the command layer.

This project is especially relevant to the supplied On-Device Speech AI
role.

### 4.2 Target platform

Primary: - Android device powered by a supported Qualcomm Snapdragon SoC
with an accessible QNN deployment path.

Secondary: - Windows on Snapdragon device, if available, to demonstrate
cross-platform Qualcomm deployment.

Important: Qualcomm NPU availability and supported operations depend on
the SoC, OS, driver, QNN SDK, model graph, and runtime versions. Confirm
the exact device/SDK combination before committing to a performance
target.

### 4.3 Model and inference stack

Recommended implementation path: - Model: a compact offline ASR model
such as Whisper tiny/small or a streaming ASR architecture selected for
the device budget. - Training/adaptation: PyTorch and Hugging Face
Transformers where appropriate. - Export/interchange: ONNX. - Runtime:
ONNX Runtime. - Qualcomm acceleration: ONNX Runtime QNN Execution
Provider backed by Qualcomm AI Engine Direct (QNN SDK). - Audio capture:
Android AudioRecord; Windows audio capture for the optional Windows
target. - Audio processing: 16 kHz mono PCM, voice activity detection
(VAD), chunking, resampling, and optional noise suppression. -
Application layer: Kotlin + JNI/C++ where native integration is needed;
alternatively a C++ inference service for Windows.

Do not assume a full Whisper graph will map entirely to the NPU. Profile
operator placement and fallback. If the selected ASR model is a poor fit
for QNN, use a compact streaming model with better operator coverage and
document the reason.

### 4.4 Functional requirements

1.  Record microphone input with permission handling.
2.  Display live or chunked transcription.
3.  Support a small offline command vocabulary / intent set.
4.  Execute local actions only after intent confidence and confirmation
    rules pass.
5.  Show transcript, timestamps, confidence (where model provides it),
    and processing time.
6.  Provide a noise-condition test mode: quiet room, background
    conversation, and moderate environmental noise.
7.  Provide a runtime diagnostics screen: CPU/QNN provider, operator
    fallback summary, model precision, audio chunk size, and latency.
8.  Work without internet after model installation.

### 4.5 Optimization experiments

Compare: - CPU baseline. - QNN HTP/NPU path where supported. - FP32 or
FP16 baseline versus supported quantized format (for example W8A16 or
INT8 where the model and tooling support it). - Different audio chunk
sizes and overlap settings. - VAD enabled versus disabled. - Streaming
versus batch transcription.

Measure: - Word Error Rate (WER) on a fixed test set. - Real-time factor
(RTF). - First-token / first-partial-transcript latency. -
End-of-utterance to final-transcript latency. - CPU utilization and
memory footprint. - Energy or battery drain over a fixed-duration test,
if measurable. - NPU execution coverage and CPU fallback percentage.

### 4.6 Acceptance criteria

-   Offline transcription works on the selected physical target.
-   A QNN execution path is demonstrated on a supported Qualcomm device,
    or the report clearly records why the selected hardware/runtime
    combination could not use the NPU.
-   CPU and accelerated paths are benchmarked under the same conditions.
-   Include a short video demonstrating microphone capture,
    transcription, command execution, and diagnostics.
-   Include a model card documenting dataset, language, limitations, and
    expected acoustic conditions.

------------------------------------------------------------------------

## 5. Project 3 --- SentinelEdge: Industrial Safety & Perimeter Monitor

### 5.1 Product concept

A small edge-AI monitoring system for a workshop, warehouse, lab, or
restricted area. It processes camera streams locally and raises events
for:

-   Person and vehicle detection.
-   PPE detection (helmet / safety vest), using a suitable
    custom-trained model.
-   Restricted-zone intrusion.
-   Person counting and occupancy.
-   Loitering or dwell-time alerts.
-   Optional line-crossing and entry/exit counting.

The system must continue operating if the internet connection is
unavailable. Store events locally and expose a local dashboard.

### 5.2 Hardware matrix

**Primary modern target --- NVIDIA Jetson Orin Nano** - Ubuntu-based
Jetson Linux / supported JetPack release for the board. - NVIDIA CUDA
and TensorRT. - Python for orchestration; C++ optional for
performance-sensitive pipeline components. - GStreamer / OpenCV for
camera ingestion. - TensorRT engine generated for the actual target
device and software stack.

**Compatibility target --- original Jetson Nano** - Treat as a legacy
compatibility target, not the primary modern deployment platform. - Its
older JetPack/CUDA/TensorRT stack constrains current model and package
compatibility. - Use a known-compatible lightweight model and build the
engine on the device or a matching environment. - Document the exact
JetPack, CUDA, TensorRT, Python, and OS versions. Do not promise that a
current YOLO release or current TensorRT engine will run unchanged.

**Low-cost target --- Raspberry Pi 4** - Raspberry Pi OS 64-bit. -
Python or C++ with OpenCV. - YOLO nano model exported to NCNN for CPU
inference. - Use a low input resolution and tune frame sampling to fit
CPU and thermal limits. - Optional Coral USB Edge TPU experiment only if
the model can be converted to the Edge TPU-supported INT8 subset; do not
assume a generic YOLO export is automatically compatible. - Do not
describe the Hailo AI HAT+ as a Pi 4 accessory without verifying its
board compatibility; current Hailo Raspberry Pi AI HAT products are
associated with Raspberry Pi 5.

### 5.3 Model and inference stack

-   Model: YOLO26n or YOLO11n for baseline object detection.
-   Custom model: fine-tune for hard hats, safety vests, or
    site-specific objects using a properly labeled dataset.
-   Jetson runtime: TensorRT FP16; INT8 with representative calibration
    data if accuracy and operator support permit.
-   Raspberry Pi 4 runtime: NCNN CPU inference.
-   Video ingest: OpenCV or GStreamer.
-   Event logic: Python service with configurable zones, line crossing,
    dwell-time thresholds, and event deduplication.
-   Local API: FastAPI.
-   Dashboard: lightweight React or Streamlit interface.
-   Local storage: SQLite for events and configuration; local image
    snapshots with retention policy.
-   Messaging: MQTT optional for local IoT integration.

### 5.4 Functional requirements

1.  Ingest one or more USB/CSI/RTSP camera streams, subject to hardware
    capacity.
2.  Run object detection locally.
3.  Draw bounding boxes and display class/confidence.
4.  Configure polygonal restricted zones and virtual tripwires.
5.  Generate events for intrusion, PPE violation, and occupancy
    threshold.
6.  Deduplicate repeated alerts using cooldown and track identity where
    feasible.
7.  Persist event timestamp, camera ID, event type, confidence, model
    version, and optional snapshot path.
8.  Expose local REST endpoints for health, metrics, camera status, and
    event retrieval.
9.  Provide a local dashboard with live stream, event timeline, and
    device performance.
10. Recover gracefully after camera disconnect or inference-process
    restart.

### 5.5 Optimization experiments

On Jetson Orin Nano: - PyTorch baseline if practical, then TensorRT
FP16. - TensorRT INT8 with calibration data. - Compare 320, 416, and 640
input resolutions. - Measure throughput with one and multiple streams. -
Measure end-to-end event latency, not only model inference time.

On Raspberry Pi 4: - NCNN CPU baseline. - Compare model sizes and input
resolutions. - Test frame skipping / adaptive sampling. - Measure
sustained performance and thermal behavior.

Metrics: - mAP50 and mAP50-95. - Median and p95 inference latency. -
End-to-end alert latency. - FPS per stream. - CPU/GPU utilization and
RAM. - Model and engine sizes. - Temperature and throttling under
sustained load. - Event precision/recall for intrusion and PPE rules.

### 5.6 Acceptance criteria

-   Jetson Orin Nano runs the optimized model using TensorRT.
-   Raspberry Pi 4 runs a lightweight exported model using NCNN, with
    measured performance and documented limitations.
-   The system continues detecting and recording events with internet
    disconnected.
-   A simulated intrusion triggers a local event and appears in the
    dashboard.
-   Include a comparison table showing the same model/use case across
    the two hardware classes.
-   Include a deployment guide with exact hardware and software
    versions.

------------------------------------------------------------------------


---

## 6. Project 4 — RoboInspect: Factory Robot Vision & Quality Control

### 6.1 Product concept

A robot-mounted perception system for a manufacturing cell. The camera observes parts on a conveyor or work surface and provides structured visual information to a robot or PLC-facing application.

Primary use cases:
- Part detection and localization before pick-and-place.
- Part orientation / 6D pose estimation for robotic grasping.
- Visual quality inspection: missing components, incorrect assembly, surface defects, or dimensional anomalies.
- Bin-picking assistance under controlled lighting.
- Workcell safety-zone monitoring as a separate, non-safety-rated perception feature.

Start with one tightly scoped demonstration: detect a known set of parts, estimate their image-space location and orientation, transform coordinates into the robot frame using calibrated camera geometry, and publish a ROS 2 message. Add robot motion only in simulation first.

### 6.2 Target platform and hardware

Primary:
- NVIDIA Jetson Orin Nano or Orin NX for compact robot-mounted inference.
- Industrial x86 PC with NVIDIA GPU as an alternative edge controller.
- USB3, GigE Vision, or CSI camera depending on the platform.
- Optional 6-axis collaborative robot or desktop robot arm for a controlled demo.

Simulation:
- NVIDIA Isaac Sim for synthetic scenes, camera simulation, robot-cell layout, and repeatable testing.
- ROS 2 with RViz for visualization and integration testing.

### 6.3 Popular framework stack

- Robotics middleware: ROS 2 (select a supported distribution compatible with the target OS and vendor stack).
- Robot manipulation: MoveIt 2.
- NVIDIA robotics acceleration: Isaac ROS packages where supported, including hardware-accelerated image processing and DNN inference components.
- Simulation: NVIDIA Isaac Sim; Gazebo as an open-source alternative.
- Vision: YOLO detection / segmentation / pose model, OpenCV, optionally FoundationPose for supported object-pose workflows.
- Inference: TensorRT on Jetson; ONNX Runtime on supported x86/Windows/Linux deployments; OpenVINO as an alternative for Intel CPU/iGPU/NPU hardware.
- Data and messaging: ROS 2 topics, services and actions; optional MQTT or OPC UA gateway for factory integration.
- Calibration: OpenCV camera calibration and hand-eye calibration workflow.

Framework compatibility changes by release. Pin the ROS 2 distribution, JetPack, Isaac ROS version, CUDA, TensorRT, and camera drivers as a tested matrix.

### 6.4 Functional requirements

1. Capture frames from a calibrated camera.
2. Detect and classify target parts.
3. Optionally segment parts to improve object boundaries.
4. Estimate object pose or image-space orientation for the selected task.
5. Convert detections into a documented coordinate frame.
6. Publish detections and pose estimates as ROS 2 messages.
7. Display camera feed, detections, coordinate axes, and robot state in RViz or a lightweight dashboard.
8. Include a simulation mode that does not require physical robot hardware.
9. Include confidence thresholds, stale-detection handling, and a safe stop / no-action behavior when perception is uncertain.
10. Log inference latency, dropped frames, detection confidence, calibration version, and model version.

### 6.5 Optimization and evaluation

Compare:
- PyTorch reference model versus ONNX export.
- TensorRT FP16 versus INT8 where supported.
- YOLO detection versus segmentation for the chosen part-localization task.
- Different image resolutions and camera frame rates.
- GPU inference with asynchronous capture and preprocessing.

Measure:
- Detection mAP and per-class precision/recall.
- Pose error in millimeters/degrees if pose estimation is implemented.
- Pick-point localization error in robot coordinates.
- Camera-to-ROS-message latency and p95 latency.
- End-to-end cycle time, dropped frames, GPU/CPU/RAM usage.
- Performance under changes in lighting, occlusion, and part orientation.

### 6.6 Acceptance criteria

- A ROS 2 node publishes detections from a live camera or reproducible simulation.
- Coordinate frames and camera calibration are documented.
- A simulated pick-and-place workflow consumes perception output through MoveIt 2 or a documented robot interface.
- The system fails safely when confidence is low or detections become stale.
- Benchmark results are measured on the named hardware.
- Include a video showing the simulated or physical workcell and the perception-to-robot data flow.

**Safety note:** This is a portfolio perception prototype, not a certified industrial safety system. Do not use ordinary object detection as a substitute for safety-rated scanners, interlocks, emergency stops, or certified robot safety functions.

---

## 7. Project 5 — AeroScan: Autonomous Drone Inspection & Visual Surveying

### 7.1 Product concept

An edge-vision payload for inspecting infrastructure and industrial assets. The drone performs a preplanned survey while the companion computer processes camera frames locally.

Suitable portfolio scenarios:
- Power-line or utility asset visual inspection from safe, authorized stand-off distances.
- Roof, bridge, solar-farm, or wind-turbine visual inspection.
- Detection and inventory of visible infrastructure components.
- Construction-site progress snapshots and change detection.
- Landing-zone or obstacle perception as a research demonstration, not as the sole flight-safety mechanism.

Keep the first version advisory: detect and geotag observations, but do not let an experimental neural network independently control flight.

### 7.2 Target platform and flight stack

- Flight controller: PX4-compatible hardware.
- Companion computer: Jetson Orin Nano/NX or another supported low-power ARM/Linux computer.
- Flight communication: MAVLink.
- Application SDK: MAVSDK for high-level telemetry and mission interaction.
- Robotics integration: ROS 2 and the PX4 ROS 2 interface where appropriate.
- Video: CSI or USB camera; GStreamer for capture and streaming.
- Vision: YOLO detection/segmentation, OpenCV, optional visual tracking.
- Inference: TensorRT on Jetson; ONNX Runtime on supported alternative edge platforms.
- Optional multi-stream/video analytics: NVIDIA DeepStream on supported NVIDIA platforms.

Do not assume Raspberry Pi 4 is suitable for high-resolution, high-FPS drone inference. It can be used for lightweight low-rate perception experiments, but verify power, thermal, vibration, and latency constraints before selecting it for flight.

### 7.3 Functional requirements

1. Receive camera frames on the companion computer.
2. Run local object detection or inspection classification.
3. Attach timestamp and available vehicle position/attitude metadata to each observation.
4. Save selected image crops and structured event records locally.
5. Display detections and telemetry in a ground-station-style dashboard.
6. Support offline inference and store-and-forward synchronization after landing.
7. Monitor compute temperature, utilization, memory, dropped frames, and model latency.
8. Provide a simulation mode using PX4 SITL and a compatible simulator before any flight tests.
9. Include a manual disable / safe fallback path; perception output must not override flight-controller safety logic.
10. Include a privacy-aware data retention policy and blur people or sensitive details where appropriate.

### 7.4 Optimization and evaluation

Compare:
- YOLO nano model at multiple input resolutions.
- TensorRT FP16 and INT8 where supported.
- Frame sampling versus continuous inference.
- Detection-only versus detection plus tracking.
- GStreamer pipeline configurations and CPU/GPU preprocessing.

Measure:
- mAP / precision / recall on a fixed inspection dataset.
- End-to-end frame-to-event latency.
- Sustained FPS and dropped-frame rate.
- Power draw and energy consumption during a representative mission.
- Companion-computer temperature and throttling.
- Geotag error introduced by timestamp alignment and sensor synchronization.
- Storage generated per flight / inspection hour.

### 7.5 Acceptance criteria

- PX4 SITL or a supported simulator sends telemetry to the companion application.
- The application performs local inference and associates detections with timestamped telemetry.
- Inspection events are stored locally and viewable after the simulated mission.
- The system operates without internet for the inference and event-capture path.
- Include a recorded simulation demo and a hardware benchmark.
- Any real-world flight test is conducted legally, with appropriate permissions, visual line-of-sight and safety procedures, and a human pilot retaining control.

**Safety note:** Do not use the prototype as an autonomous obstacle-avoidance, detect-and-avoid, or flight-critical system. Flight control and failsafe behavior must remain with the certified/approved flight stack and responsible operator.

---

## 8. Expanded framework and hardware selection matrix

| Deployment environment | Strong framework choices | Typical model/runtime path | What the portfolio demonstrates |
|---|---|---|---|
| Android phones | Kotlin, CameraX, LiteRT, NNAPI, GPU delegate | PyTorch → TFLite/LiteRT | Mobile inference and app lifecycle integration |
| Qualcomm Android / Windows ARM | Qualcomm QNN SDK, ONNX Runtime QNN EP, Android NDK | PyTorch → ONNX → QNN | NPU execution, operator coverage and fallback analysis |
| NVIDIA Jetson | JetPack, CUDA, TensorRT, DeepStream, GStreamer | PyTorch → ONNX → TensorRT | GPU acceleration and embedded video analytics |
| Raspberry Pi 4 | NCNN, OpenCV, GStreamer | YOLO export → NCNN | CPU-constrained edge inference |
| Intel edge PC | OpenVINO, ONNX Runtime, OpenCV | PyTorch → ONNX → OpenVINO IR | CPU/iGPU/NPU inference on Intel platforms |
| Robotics | ROS 2, MoveIt 2, Isaac ROS, Isaac Sim, Gazebo | ROS 2 nodes + TensorRT / supported runtime | Real-time perception integration and robot workflows |
| Drones | PX4, MAVLink, MAVSDK, ROS 2, GStreamer | Camera pipeline → TensorRT / ONNX Runtime | Companion-computer perception and telemetry integration |
| Cross-platform model deployment | ONNX, ONNX Runtime, OpenCV | Framework export → ONNX | Portable model packaging and runtime comparisons |

### Additional frameworks worth learning

Prioritize these based on the hardware you can actually access:

1. **ROS 2** — essential for robotics integration; understand nodes, topics, services, actions, TF2, rosbag, QoS, and lifecycle nodes.
2. **NVIDIA Isaac ROS / Isaac Sim** — valuable for accelerated robotics perception and simulation in NVIDIA ecosystems.
3. **NVIDIA DeepStream** — useful for multi-camera and production video analytics pipelines on NVIDIA hardware.
4. **OpenVINO** — useful for deploying and optimizing models on Intel CPU, integrated GPU, and supported NPU devices.
5. **ExecuTorch** — worth exploring for PyTorch-native edge deployment, especially mobile and embedded use cases where supported backends fit the target.
6. **MNN** — cross-platform inference engine used in mobile and edge deployment scenarios.
7. **RKNN Toolkit / RKNN Runtime** — relevant for Rockchip NPU boards such as supported RK3588 devices; requires model conversion and operator compatibility checks.
8. **HailoRT / Hailo Dataflow Compiler** — relevant for supported Hailo accelerators and compatible host boards; verify exact board and model support.
9. **GStreamer** — critical for robust camera/video pipelines, especially embedded and multi-stream deployments.
10. **OpenCV** — still a core tool for image processing, calibration, geometry, and postprocessing.

Do not try to use every framework in every project. A strong portfolio explains why a runtime was selected, proves that it runs on the target, and compares it against a sensible baseline.

---

## 9. Updated portfolio-to-job mapping

| Role requirement | Project evidence |
|---|---|
| Mobile on-device ML | PocketVision: Android, Kotlin, CameraX, LiteRT |
| Qualcomm NPU deployment | EdgeVoice: ONNX Runtime QNN EP, operator placement and fallback |
| Speech AI | EdgeVoice: offline ASR, VAD, WER and real-time factor |
| Embedded Linux / IoT | SentinelEdge: Jetson TensorRT and Pi 4 NCNN |
| Industrial computer vision | SentinelEdge: PPE, intrusion, occupancy, local event processing |
| Factory robotics | RoboInspect: ROS 2, MoveIt 2, Isaac ROS/Sim, camera calibration, pose and pick-point localization |
| Drone / autonomous systems | AeroScan: PX4, MAVLink/MAVSDK, companion-computer perception, telemetry alignment |
| Model optimization | FP16, INT8 / W8A16 where supported, pruning where justified, input-size and pipeline tuning |
| Production integration | APIs, ROS 2 interfaces, dashboards, logs, recovery, offline operation |
| Forward-deployed engineering | Hardware compatibility matrix, requirements, acceptance tests, integration guides, measured trade-offs |

---

## 10. Recommended implementation order for the five-project portfolio

1. **PocketVision:** fastest route to a polished mobile demo and LiteRT deployment evidence.
2. **SentinelEdge:** establishes embedded Linux, Jetson TensorRT, Raspberry Pi and camera pipeline skills.
3. **RoboInspect:** adds a high-value robotics story with ROS 2, Isaac Sim and robot perception.
4. **EdgeVoice:** directly targets the speech-AI role and Qualcomm QNN deployment requirement. Prioritize acquiring access to a supported Snapdragon device early.
5. **AeroScan:** adds PX4, MAVLink, GStreamer and drone companion-computer experience. Begin with simulation before hardware flight tests.

If time is limited, complete three projects deeply rather than five superficially. The strongest first three for the supplied job are PocketVision, EdgeVoice, and SentinelEdge; RoboInspect and AeroScan broaden the portfolio toward robotics and autonomous systems.

---

## 11. Shared engineering architecture

Use a monorepo with shared contracts and independent deployment
applications.

``` text
edge-ai-portfolio/
├── README.md
├── docs/
│   ├── architecture.md
│   ├── hardware-matrix.md
│   ├── benchmarking-methodology.md
│   ├── model-cards/
│   └── deployment-guides/
├── shared/
│   ├── schemas/
│   ├── preprocessing/
│   ├── postprocessing/
│   └── benchmark/
├── pocketvision-android/
│   ├── app/
│   ├── model/
│   └── benchmarks/
├── edgevoice/
│   ├── android/
│   ├── windows/
│   ├── models/
│   └── benchmarks/
├── sentineledge/
│   ├── edge-agent/
│   ├── api/
│   ├── dashboard/
│   ├── configs/
│   └── benchmarks/
├── model-training/
│   ├── datasets/
│   ├── configs/
│   ├── training/
│   └── export/
└── scripts/
    ├── export_models.py
    ├── validate_exports.py
    └── collect_device_metrics.py
```

### Shared inference contract

Every deployment adapter should expose a consistent interface:

-   `load_model(model_artifact, runtime_config)`
-   `warmup(iterations)`
-   `infer(input_tensor)`
-   `get_runtime_info()`
-   `get_device_metrics()`
-   `close()`

Every inference result should include: - `model_name` -
`model_version` - `runtime` - `device` - `precision` - `input_shape` -
`inference_latency_ms` - `preprocess_latency_ms` -
`postprocess_latency_ms` - `detections` or task-specific output -
`timestamp`

Use the same preprocessing and postprocessing test vectors across
runtimes to prevent misleading benchmark comparisons.

## 12. Model export and optimization pipeline

Create a repeatable pipeline:

1.  Train or fine-tune the PyTorch model.
2.  Freeze the dataset split and evaluation configuration.
3.  Evaluate the FP32 reference model.
4.  Export to the target runtime format.
5.  Run numerical/output parity tests against the reference.
6.  Apply supported quantization using representative calibration data.
7.  Evaluate accuracy after conversion.
8.  Benchmark on the physical target.
9.  Package the artifact with metadata and checksums.
10. Publish a model card and deployment report.

### Runtime selection guide

  -----------------------------------------------------------------------
  Target            Preferred runtime Model artifact    Acceleration
  ----------------- ----------------- ----------------- -----------------
  Android           LiteRT /          `.tflite`         CPU, GPU
  general-purpose   TensorFlow Lite                     delegate, NNAPI
                                                        where supported

  Android /         ONNX Runtime +    `.onnx` /         Qualcomm HTP/NPU
  Qualcomm          QNN EP            QNN-compiled      where supported
  Snapdragon                          graph             

  Windows on        ONNX Runtime +    `.onnx`           Qualcomm NPU
  Snapdragon        QNN EP                              where supported

  Windows x64 /     ONNX Runtime      `.onnx`           CPU, CUDA,
  general desktop                                       DirectML
                                                        depending on
                                                        device

  Jetson Orin Nano  TensorRT          `.engine`         NVIDIA GPU

  Original Jetson   Version-pinned    compatible engine NVIDIA GPU,
  Nano              TensorRT                            legacy software
                                                        constraints

  Raspberry Pi 4    NCNN              NCNN model        ARM CPU / NEON
                                      directory         

  Raspberry Pi with Vendor runtime    vendor-specific   Depends on exact
  compatible                          artifact          accelerator and
  accelerator                                           board
  -----------------------------------------------------------------------

Terminology: - "Qualcomm QNN" means Qualcomm AI Engine Direct / QNN SDK.
It is not "Qualamm". - ONNX is a model interchange format; ONNX Runtime
is the inference runtime. - LiteRT is the current Google branding for
the TensorFlow Lite runtime ecosystem. In project documentation, mention
"LiteRT (TensorFlow Lite)" to make the stack recognizable. - TensorRT
engines are hardware/software-stack specific. Build and validate them
for the target Jetson environment.

## 13. Benchmarking standard

Do not publish invented performance numbers. Every number in the
portfolio must come from a recorded run on named hardware.

For every benchmark, record:

  Field             Description
  ----------------- ------------------------------------------------
  Device            Exact board / phone / SoC / RAM
  OS and version    Exact OS image and build
  Runtime           LiteRT, QNN EP, TensorRT, NCNN, etc.
  Runtime version   Exact package / SDK version
  Model             Architecture and checkpoint
  Precision         FP32, FP16, INT8, W8A16
  Input             Resolution, batch, audio sample rate/chunk
  Warm-up           Number of warm-up iterations
  Runs              Number of measured iterations
  Latency           Median, p90, p95
  Throughput        FPS or real-time factor
  Memory            Peak RAM / VRAM where measurable
  Power             Watts or energy per minute where measurable
  Accuracy          mAP / WER / task metric
  Thermal state     Ambient conditions and throttling observations

Benchmark both model-only latency and end-to-end application latency.
Include warm and sustained runs. Keep the input data and test conditions
fixed when comparing runtimes.

## 14. Repository quality and delivery expectations

Each project must include:

-   Clear README with product demo GIF/video and architecture diagram.
-   `requirements.txt`, lockfile, Gradle configuration, or container
    definition as appropriate.
-   Model download/export instructions; do not commit large model
    weights unless licensing permits.
-   Dataset source, license, labeling instructions, and split
    definitions.
-   Model card with intended use, limitations, and known failure cases.
-   Reproducible evaluation and benchmark scripts.
-   Device setup and deployment instructions.
-   Unit tests for preprocessing, postprocessing, event logic, and API
    contracts.
-   Integration tests on target hardware where possible.
-   Logs and diagnostic output useful for field debugging.
-   A short customer integration guide explaining hardware
    prerequisites, API/interface, performance expectations, and
    troubleshooting.

### Suggested CI

-   Lint and static checks on every pull request.
-   Unit tests on a standard Linux runner.
-   Export smoke test for supported model formats.
-   Numerical parity tests on a small fixed test set.
-   Hardware benchmarks as manually triggered or self-hosted
    device-runner jobs.
-   Store benchmark results as versioned JSON/CSV artifacts.

## 15. Delivery plan

Build in the following order to get demonstrable results early.

### Phase 1 --- Shared foundation

-   Create monorepo and common inference result schema.
-   Select one small YOLO checkpoint and one dataset.
-   Implement export and parity-validation scripts.
-   Define benchmark format and capture baseline measurements.

### Phase 2 --- PocketVision

-   Build CameraX preview and LiteRT inference.
-   Add object counting and performance diagnostics.
-   Export and compare optimized variants.
-   Record physical-device demo and benchmark.

### Phase 3 --- SentinelEdge

-   Deploy first on Jetson Orin Nano with TensorRT.
-   Implement zones, events, local API, and dashboard.
-   Port a smaller model to Raspberry Pi 4 with NCNN.
-   Capture cross-device benchmark and thermal results.
-   Add original Jetson Nano compatibility only if the exact legacy
    software environment is available.

### Phase 4 --- EdgeVoice

-   Start with a compact offline ASR model and CPU baseline.
-   Integrate ONNX Runtime.
-   Add QNN provider on a confirmed supported Snapdragon device.
-   Measure operator coverage, fallback, WER, RTF, and latency.
-   Add offline command execution and demo.

### Phase 5 --- Portfolio packaging

-   Publish architecture and hardware compatibility documents.
-   Record three short demos.
-   Publish reproducible benchmark tables.
-   Write one technical case study per project: constraint → design
    choice → optimization → measured result → trade-off.

## 16. What the portfolio should prove to recruiters

  -----------------------------------------------------------------------
  Job requirement                     Evidence in portfolio
  ----------------------------------- -----------------------------------
  Deploy ML models to real devices    Three physical-device deployments

  Android experience                  PocketVision with Kotlin, CameraX,
                                      LiteRT

  Qualcomm / NPU experience           EdgeVoice with ONNX Runtime QNN
                                      Execution Provider

  Embedded Linux / IoT                SentinelEdge on Jetson and
                                      Raspberry Pi

  Model optimization                  FP16, INT8 / W8A16 where supported,
                                      input-size experiments

  CPU/GPU/NPU trade-offs              Runtime and hardware benchmark
                                      reports

  Speech AI                           Offline transcription, VAD, command
                                      recognition, WER

  Computer vision                     YOLO detection, tracking/rules, mAP

  Production integration              Local API, event pipeline,
                                      dashboard, recovery, diagnostics

  Forward-deployed engineering        Hardware matrix, requirements,
                                      integration guide, issue log,
                                      acceptance tests
  -----------------------------------------------------------------------

## 17. Scope discipline and technical caveats

-   Do not attempt to support every board in the first release. Get one
    physical target working end-to-end per project, then add
    compatibility targets.
-   Use Jetson Orin Nano as the primary Jetson target. The original
    Jetson Nano is a legacy board with older software support; make it a
    clearly labeled compatibility exercise.
-   Raspberry Pi 4 has no built-in general-purpose NPU. NCNN CPU
    inference is a valid demonstration. Add an external accelerator only
    after verifying board, runtime, model-operator, and compiler
    compatibility.
-   Qualcomm QNN acceleration requires a supported Qualcomm SoC and
    compatible SDK/runtime/driver combination. A successful ONNX export
    alone does not prove NPU execution.
-   INT8 quantization can reduce model size and improve throughput, but
    may reduce accuracy or fail to accelerate if operators are
    unsupported. Always benchmark and validate.
-   YOLO model licensing must be reviewed before distributing weights or
    using the implementation commercially. Check the applicable
    Ultralytics license and dataset licenses.
-   Never claim "real-time", "NPU accelerated", or a particular FPS
    unless the physical-device benchmark demonstrates it.

## 18. External technical references

-   Ultralytics export formats and quantization:
    https://docs.ultralytics.com/modes/export
-   Ultralytics ONNX deployment:
    https://docs.ultralytics.com/integrations/onnx
-   ONNX Runtime Qualcomm QNN Execution Provider:
    https://onnxruntime.ai/docs/execution-providers/QNN-ExecutionProvider
-   LiteRT documentation: https://ai.google.dev/edge/litert
-   NVIDIA Jetson developer documentation:
    https://developer.nvidia.com/embedded/jetson
-   NCNN project: https://github.com/Tencent/ncnn
-   Android CameraX: https://developer.android.com/media/camera/camerax

------------------------------------------------------------------------

## Final portfolio deliverables

At completion, publish:

1.  `pocketvision-android` --- installable Android app, LiteRT model,
    demo, and mobile benchmark.
2.  `edgevoice` --- offline speech application, ONNX/QNN integration,
    WER and latency report.
3.  `sentineledge` --- Jetson TensorRT + Raspberry Pi 4 NCNN
    deployments, local dashboard, and cross-device benchmark.
4.  A top-level portfolio page linking the three case studies, hardware
    used, model artifacts, measured results, and short demos.

**Definition of done:** Each project runs on its named physical target,
works offline for its core inference path, has reproducible evaluation,
and includes measured performance and documented limitations.

---

## 19. Cross-cutting capability — Local LLMs and multimodal AI

The portfolio should also demonstrate local generative AI, not only discriminative models such as YOLO and ASR. Add a compact sixth showcase or an optional module called **LocalPilot — Private On-Device AI Assistant**.

### 19.1 Product concept

A fully local assistant for technicians, field engineers, factory operators, or drone inspection teams. It should answer questions from a small local knowledge base, summarize inspection notes, convert voice instructions into structured tasks, and explain device diagnostics without sending data to a cloud API.

Example workflows:
- Ask questions about a locally stored equipment manual.
- Summarize inspection events generated by SentinelEdge or AeroScan.
- Turn a spoken maintenance note into a structured work order.
- Explain an error log using a local coding/instruction model.
- Search local documents with embeddings and a small vector index.

The assistant must clearly identify when it does not know an answer. For operational actions, require confirmation and use deterministic application APIs rather than allowing an LLM to directly control hardware.

### 19.2 Runtime selection by hardware

| Runtime | Python package / interface | Best fit | Model format | Notes |
|---|---|---|---|---|
| ONNX Runtime | `onnxruntime`, `onnxruntime-genai` | Cross-platform model inference and supported generative models | ONNX / runtime-specific model package | Execution Providers include CPU and supported accelerator backends; actual EP availability is platform-specific |
| llama.cpp | `llama-cpp-python` | Quantized local LLMs on CPU and supported GPU backends | GGUF | Strong general-purpose local LLM option; supports CPU and configured CUDA, Metal, Vulkan and other backends depending on build |
| Apple MLX | `mlx`, `mlx-lm` | Apple Silicon local LLM experimentation | MLX arrays/weights and supported model conversions | Native Apple Silicon framework; do not claim it is universally faster than llama.cpp—benchmark the same model, quantization, context and prompt |
| LiteRT | `ai-edge-litert` | Android and supported edge inference workloads | `.tflite` and supported LiteRT artifacts | Strong fit for mobile/edge vision and audio; generative model support and accelerator coverage depend on model and device |
| ExecuTorch | `executorch` | PyTorch-oriented mobile and edge deployment | `.pte` | Ahead-of-time export/runtime approach; backend and operator support must be checked for the target |
| MLC LLM | MLC LLM runtime/toolchain | Compiled LLM deployment across supported platforms and accelerators | MLC-compiled model package | Useful alternative for compiled LLM deployment; validate supported target/backend combinations |
| whisper.cpp | `whisper.cpp` (Python bindings available in ecosystem) | Local speech-to-text | Whisper model files in supported converted formats | CPU and supported accelerator backends; useful for offline transcription |
| faster-whisper | `faster-whisper` | Efficient Whisper transcription on supported CPU/GPU systems | CTranslate2 model format | Python-friendly; benchmark on target hardware and verify CUDA/cuDNN compatibility |

**Important runtime distinction:** ONNX is a portable model interchange format; ONNX Runtime is an inference engine. ONNX Runtime does not automatically route every model to every NPU. Execution Provider support, operator coverage, graph partitioning, drivers, and SDK versions determine what actually accelerates.

### 19.3 Suggested model families

Choose models based on license, memory, context length, language, quantization availability, and runtime support. Model availability and version naming change quickly, so record the exact model ID, revision, license, and artifact checksum in the project.

| Task | Candidate open-weight model families | Deployment considerations |
|---|---|---|
| General assistant / reasoning | Qwen family, Llama family, Gemma family, Mistral family | Choose a parameter size and quantization that fit the target memory budget; verify each model's license |
| Coding / log explanation | Qwen Coder family, other compact code-tuned open-weight models | Use a small model for local diagnostics; test code correctness rather than relying on fluent output |
| Image and document understanding | Gemma multimodal variants, Qwen-VL family, supported Mistral multimodal models | VLM memory and latency are substantially higher than a small detector; test image resolution and context budget |
| Speech recognition | Whisper via faster-whisper or whisper.cpp; compact streaming ASR models | Measure WER, real-time factor, partial-result latency and language coverage |
| Embeddings | compact multilingual / general embedding models | Choose based on document language and vector dimension; run locally and persist model version |
| Reranking | compact cross-encoder reranker | Optional for local RAG; adds latency and memory |

Do not hard-code claims such as “7B fits in 8 GB” or “30B fits in 24 GB” as universal rules. Required memory depends on quantization, KV cache, context length, runtime overhead, batch size, and whether weights are shared with other processes. Estimate memory, then measure it on the actual target.

### 19.4 LocalPilot functional requirements

1. Run a selected quantized GGUF model through llama.cpp on Linux or Windows.
2. Add an Apple Silicon MLX comparison only if an Apple Silicon machine is available.
3. Provide a local HTTP API for chat and structured outputs.
4. Build a local RAG pipeline over equipment manuals and project documentation.
5. Run local embeddings and optional reranking.
6. Add an offline speech input path using whisper.cpp or faster-whisper where hardware permits.
7. Add an optional local VLM path for inspection-image question answering.
8. Provide source citations to local documents for RAG answers.
9. Keep all document ingestion, embeddings, retrieval, and generation local.
10. Require explicit confirmation before invoking any action that changes device configuration or triggers a physical process.

### 19.5 Evaluation and acceptance criteria

Measure:
- Time to first token and tokens per second.
- Prompt processing speed and generation speed separately.
- Peak RAM / VRAM and model artifact size.
- Context length and KV-cache memory.
- RAG retrieval recall / precision and answer faithfulness on a fixed evaluation set.
- Speech WER and end-of-utterance latency where voice is enabled.
- VLM task accuracy and image processing latency where image input is enabled.
- Startup time and cold-start behavior.

Acceptance:
- A quantized local model runs without a cloud API.
- The assistant answers questions using a small local document collection and provides document/page references.
- The API exposes health, model metadata, and generation metrics.
- The README records the exact model revision, quantization, runtime build, hardware, OS, and benchmark conditions.
- A demo shows airplane-mode operation and makes clear which functions are local.

### 19.6 Suggested hardware mapping for LocalPilot

- **Linux / Windows NVIDIA workstation:** llama.cpp with a CUDA-enabled build; optionally benchmark ONNX Runtime GenAI for a supported model.
- **Apple Silicon Mac:** MLX / mlx-lm versus llama.cpp with Metal; compare identical model and quantization where possible.
- **Qualcomm Windows / Android:** investigate ONNX Runtime QNN and supported Qualcomm generative AI tooling for the exact SoC and OS. Do not assume arbitrary GGUF models can use the Qualcomm NPU.
- **Raspberry Pi 4:** use only very small quantized models for experiments; prioritize low context length and CPU-only expectations. It is not a practical target for large VLMs.
- **Jetson Orin:** llama.cpp with a compatible CUDA build or a vendor-supported optimized LLM stack; profile memory shared with vision workloads.

---

## 20. Python on-device runtime decision guide

Use this as the default decision tree when starting a deployment:

1. **Is it a computer-vision, audio, tabular, or classical ML model?**
   - Start with ONNX Runtime for portability.
   - Use a target-specific backend when supported: QNN for supported Qualcomm devices, TensorRT for NVIDIA, OpenVINO for Intel.
   - Use LiteRT for Android/mobile and supported edge targets where its delegate and operator support match the model.
   - Consider NCNN for compact ARM/mobile vision workloads.
2. **Is it an LLM?**
   - Start with llama.cpp + GGUF for broad local CPU/GPU experimentation.
   - Use MLX on Apple Silicon when targeting an M-series Mac.
   - Evaluate ONNX Runtime GenAI or MLC LLM when their supported model/backend matrix fits the target.
   - Evaluate ExecuTorch for a PyTorch-native edge workflow with a supported backend.
3. **Is it speech recognition?**
   - Benchmark faster-whisper and whisper.cpp for local Whisper inference.
   - For streaming / low-latency speech products, also evaluate streaming ASR architectures and VAD rather than assuming batch Whisper is the best product architecture.
4. **Is the target an NPU?**
   - Confirm exact SoC, operating system, driver, SDK, runtime provider, model operators and quantization requirements first.
   - Inspect execution-provider partitioning and fallback; do not equate “model loaded” with “NPU accelerated”.
5. **Is the target a robotics or video pipeline?**
   - Treat the model runtime as one component in a larger pipeline. Measure camera capture, decode, resize, inference, tracking, ROS messaging and action latency end-to-end.

### Runtime comparison methodology

For a fair comparison, keep constant:
- Model architecture and checkpoint/revision.
- Input data and preprocessing.
- Input resolution / audio sample rate / context length.
- Precision and quantization method where comparable.
- Warm-up and run count.
- Thermal conditions and power mode.
- Batch size and concurrency.
- Accuracy evaluation split.

Report both model-only and application end-to-end metrics. State when runtimes use different kernels or quantization so comparisons are not presented as strictly equivalent.

---

## 21. Portfolio structure update

Add the optional LocalPilot module and shared runtime experiments:

```text
edge-ai-portfolio/
├── pocketvision-android/
├── edgevoice/
├── sentineledge/
├── roboinspect/
├── aeroscan/
├── localpilot/
│   ├── api/
│   ├── llm/
│   ├── embeddings/
│   ├── rag/
│   ├── speech/
│   ├── vlm/
│   └── benchmarks/
├── runtime-lab/
│   ├── onnxruntime/
│   ├── litert/
│   ├── executorch/
│   ├── llamacpp/
│   ├── mlx/
│   ├── openvino/
│   ├── tensorrt/
│   └── ncnn/
└── docs/
    ├── runtime-selection-guide.md
    ├── model-compatibility-matrix.md
    └── benchmark-results/
```

The `runtime-lab` should contain small reproducible experiments, not duplicate full applications. Each experiment should show model export, runtime loading, hardware/provider selection, parity testing, and benchmark output.
