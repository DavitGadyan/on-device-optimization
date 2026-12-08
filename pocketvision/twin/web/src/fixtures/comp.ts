// Visual-regression fixture only. Loaded with ?fixture=comp in development
// builds to reproduce the approved mockup's state for the layout comparison.
// These are the mockup's illustrative values, not measurements, and this file
// is never reachable in a production build.
import type { InferenceResult } from "@edge/ui-kit";

const SCALE = 1344 / 862;
const DY = (752 - 428 * SCALE) / 2;
const box = (x: number, y: number, w: number, h: number) => ({
  x1: x * SCALE,
  y1: y * SCALE + DY,
  x2: (x + w) * SCALE,
  y2: (y + h) * SCALE + DY,
});

export const compResult: InferenceResult = {
  model_name: "yolo26n",
  model_version: "fixture",
  runtime: "litert",
  device: "fixture",
  precision: "fp32",
  input_shape: [1, 640, 640, 3],
  preprocess_latency_ms: 1.6,
  inference_latency_ms: 18.4,
  postprocess_latency_ms: 3.1,
  timestamp: "1970-01-01T00:00:00.000Z",
  detections: [
    { ...box(176, 90, 131, 198), confidence: 0.94, class_id: 39, class_name: "bottle" },
    { ...box(309, 64, 96, 216), confidence: 0.92, class_id: 39, class_name: "bottle" },
    { ...box(518, 93, 318, 263), confidence: 0.95, class_id: 63, class_name: "laptop" },
    { ...box(361, 284, 126, 108), confidence: 0.88, class_id: 41, class_name: "cup" },
    { ...box(63, 305, 208, 86), confidence: 0.91, class_id: 76, class_name: "scissors" },
  ],
};

export const compTimings = { captureMs: 2.8, overlayMs: 2.5 };
export const compIdentity = ["YOLO26N", "LITERT", "FP32", "640 x 640"];
export const compCounts = [["bottle", 2], ["scissors", 1], ["cup", 1], ["laptop", 1]] as const;
