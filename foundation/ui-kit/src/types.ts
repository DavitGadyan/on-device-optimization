// TypeScript mirror of foundation/shared/edge_shared/schemas.py.
// The JSON Schemas in foundation/shared/schemas are the source of truth.

export type Precision = "fp32" | "fp16" | "int8" | "w8a16" | "mixed";

export interface Detection {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  confidence: number;
  class_id: number;
  class_name: string;
  track_id?: number | null;
}

export interface InferenceResult {
  model_name: string;
  model_version: string;
  runtime: string;
  device: string;
  precision: Precision;
  input_shape: number[];
  inference_latency_ms: number;
  preprocess_latency_ms: number;
  postprocess_latency_ms: number;
  detections: Detection[];
  output?: Record<string, unknown> | null;
  timestamp: string;
}

export interface LatencyStats {
  median_ms: number;
  p90_ms: number;
  p95_ms: number;
  mean_ms: number;
  min_ms: number;
  max_ms: number;
}

export interface BenchmarkRecord {
  schema_version: 1;
  record_id: string;
  project: string;
  kind: "model_only" | "end_to_end" | "sustained";
  is_desktop_twin: boolean;
  device: string;
  soc: string | null;
  ram_gb: number | null;
  os: string;
  os_version: string;
  runtime: string;
  runtime_version: string;
  provider: string;
  threads: number | null;
  model_name: string;
  model_version: string;
  artifact_sha256: string | null;
  artifact_size_bytes: number | null;
  precision: Precision;
  input_desc: string;
  warmup_iterations: number;
  measured_iterations: number;
  duration_s: number | null;
  latency: LatencyStats;
  preprocess: LatencyStats | null;
  postprocess: LatencyStats | null;
  throughput: number | null;
  throughput_unit: "fps" | "rtf" | "tokens_per_s" | null;
  peak_rss_mb: number | null;
  peak_gpu_mem_mb: number | null;
  power_w: number | null;
  temperature_start_c: number | null;
  temperature_end_c: number | null;
  throttling_observed: boolean | null;
  ambient_notes: string | null;
  accuracy: Record<string, number>;
  accuracy_dataset: string | null;
  notes: string | null;
  recorded_at: string;
}

export interface AccuracyRecord {
  schema_version: 1;
  artifact: string;
  artifact_sha256: string;
  model_name: string;
  model_version: string;
  format: string;
  precision: Precision;
  imgsz: number;
  dataset: string;
  dataset_images: number;
  metrics: Record<string, number>;
  evaluator: Record<string, string>;
  evaluated_on: string;
  recorded_at: string;
}

export interface ArtifactMeta {
  model_name: string;
  model_version: string;
  task: string;
  format: string;
  precision: Precision;
  input_shape: number[];
  layout: "NCHW" | "NHWC";
  input_dtype: string;
  output_format: "e2e" | "raw" | null;
  boxes_normalized: boolean;
  class_names: string[];
  source_checkpoint: string;
  source_sha256: string | null;
  sha256: string;
  size_bytes: number;
  exporter: Record<string, string>;
  calibration: Record<string, unknown> | null;
  license: string;
  created_at: string;
}

export interface RuntimeInfo {
  runtime: string;
  runtime_version: string;
  provider: string;
  device: string;
  precision: Precision;
  input_shape: number[];
  threads: number | null;
  extra: Record<string, unknown>;
}
