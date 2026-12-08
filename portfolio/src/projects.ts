/** Words only. Every number shown on the page comes from data.json, which is built from the recorded results. */
export interface Project {
  key: "pocketvision" | "sentineledge" | "edgevoice" | "localpilot" | "roboinspect" | "aeroscan";
  name: string; tagline: string; target: string; stack: string[]; poster: string; video: string;
  readme: string; metrics: string[]; story: { constraint: string; design: string; optimisation: string; tradeoff: string };
}

export const PROJECTS: Project[] = [
  {
    key: "pocketvision", name: "PocketVision", tagline: "Count objects with a phone camera, offline.", target: "Android phone",
    stack: ["Kotlin", "Jetpack Compose", "CameraX", "LiteRT", "YOLO26n"], poster: "media/pocketvision.png", video: "media/pocketvision.mp4",
    readme: "../pocketvision", metrics: ["map_fp32", "map_int8", "size_int8_mb", "device"],
    story: {
      constraint: "A mid-range phone, no network, a camera feed that must stay smooth.",
      design: "CameraX analysis stream at 640 × 480, one frame in flight, LiteRT with GPU, NNAPI or CPU chosen at run time and the fallback reason shown.",
      optimisation: "FP32, FP16 and INT8 exports from one checkpoint, each checked for parity against PyTorch and scored on the same 500 COCO images.",
      tradeoff: "INT8 is a third of the FP32 size for a small mAP loss; whether it is also faster depends on the phone's delegate, so the app measures it on the device.",
    },
  },
  {
    key: "sentineledge", name: "SentinelEdge", tagline: "Safety camera rules that keep working without internet.", target: "Jetson Orin Nano, Raspberry Pi 4",
    stack: ["Python", "ONNX Runtime", "TensorRT", "NCNN", "FastAPI", "React", "SQLite"], poster: "media/sentineledge.png", video: "media/sentineledge.mp4",
    readme: "../sentineledge", metrics: ["e2e_ms", "model_ms", "map_416", "jetson"],
    story: {
      constraint: "Alerts must fire with the uplink down, on cheap boards, once per person, not once per frame.",
      design: "Per-camera pipeline with reconnect, IoU tracker, zones on the floor point of each person, tripwires, dwell and occupancy, cooldown per track; the agent container has no network interface.",
      optimisation: "320, 416 and 640 px exports measured for accuracy and latency; the twin runs two streams at 416 px.",
      tradeoff: "416 px keeps most of the 640 px accuracy at less than half the latency; small or distant people are the first to be missed.",
    },
  },
  {
    key: "edgevoice", name: "EdgeVoice", tagline: "Offline voice commands with a confirmation step.", target: "Snapdragon Android phone",
    stack: ["Whisper tiny.en", "ONNX Runtime", "QNN EP", "Silero VAD", "Kotlin"], poster: "media/edgevoice.png", video: "media/edgevoice.mp4",
    readme: "../edgevoice", metrics: ["wer_int8", "rtf_int8", "intent", "npu"],
    story: {
      constraint: "Commands must work offline, and a misheard word must never stop a machine.",
      design: "VAD-cut utterances, Whisper on ONNX Runtime, a fixed grammar with confidence thresholds, and a spoken yes within 10 s for destructive commands.",
      optimisation: "Dynamic INT8 on MatMul, Gemm and Gather (Android has no ConvInteger kernel); streaming with partials that a slow device skips.",
      tradeoff: "INT8 halves compute with little loss in quiet speech but loses far more in babble noise; the NPU path is profiled, not assumed.",
    },
  },
  {
    key: "localpilot", name: "LocalPilot", tagline: "A private assistant that cites its pages or says it does not know.", target: "Laptop or workstation CPU",
    stack: ["llama.cpp", "Qwen2.5 1.5B Q4_K_M", "bge-small", "faster-whisper", "FastAPI", "React"], poster: "media/localpilot.png", video: "media/localpilot.mp4",
    readme: "../localpilot", metrics: ["cite", "answer", "abstain", "answer_s"],
    story: {
      constraint: "Manuals stay on site, answers must be checkable, and the assistant must not invent procedures.",
      design: "Page-level retrieval; weak retrieval answers 'not found' without calling the model; numbered sources with required citations; work orders proposed by the model and saved only after a person confirms.",
      optimisation: "A 1.5 B model at Q4_K_M on CPU. It ignored the instruction to cite (3 of 30 answers); a grammar that lets a statement end only with a source number raised that to 27 of 30. Work orders use a JSON-schema grammar.",
      tradeoff: "The citation grammar lowers generation speed; median answer time did not change. A small model can still merge two facts, so each statement points to the page to check.",
    },
  },
  {
    key: "roboinspect", name: "RoboInspect", tagline: "Part poses for a robot, with a no-action rule when unsure.", target: "Jetson + ROS 2 (simulated cell)",
    stack: ["ROS 2 Jazzy", "Gazebo", "MoveIt 2", "YOLO11n-obb", "ONNX Runtime"], poster: "media/roboinspect.png", video: "media/roboinspect.mp4",
    readme: "../roboinspect", metrics: ["map", "pos_err", "c2m"],
    story: {
      constraint: "A pick point in robot coordinates, from one camera, that is never stale or guessed.",
      design: "Oriented boxes, pixel-to-plane geometry with a documented calibration, vision_msgs and PoseStamped in base_link, a gate on age, confidence and reach.",
      optimisation: "Synthetic training data from the simulator with exact labels; the detector is fine-tuned on the CPU.",
      tradeoff: "Simulation proves the data flow and the safety gate; real lighting and parts still need real images.",
    },
  },
  {
    key: "aeroscan", name: "AeroScan", tagline: "Drone survey perception that geotags and never flies the drone.", target: "PX4 + companion computer (SITL)",
    stack: ["PX4 SITL", "MAVSDK", "YOLO26n", "ONNX Runtime", "FastAPI", "React"], poster: "media/aeroscan.png", video: "media/aeroscan.mp4",
    readme: "../aeroscan", metrics: ["geotag", "recall", "f2e"],
    story: {
      constraint: "Every detection must land in the right place on the map, and perception must not touch the flight.",
      design: "PX4 flies the plan; the companion tags each frame with the pose interpolated at its timestamp, keeps an inventory, pixelates people and syncs only after receipt.",
      optimisation: "Camera-to-telemetry delay is swept to show how much geotag error a bad clock causes.",
      tradeoff: "A photographed site makes the geometry exact and repeatable; it does not model motion blur, wind or terrain.",
    },
  },
];
