"""Data contracts shared by Python services, the Android apps and the web UIs.

The JSON Schemas exported from these models (``edge-schemas``) are the source
of truth for the Kotlin and TypeScript mirrors.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Precision = Literal["fp32", "fp16", "int8", "w8a16", "mixed"]
Layout = Literal["NCHW", "NHWC"]
OutputFormat = Literal["e2e", "raw"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())


class Detection(_Model):
    """One detected object, in original-image pixel coordinates."""

    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float = Field(ge=0.0, le=1.0)
    class_id: int = Field(ge=0)
    class_name: str
    track_id: int | None = None


class ArtifactMeta(_Model):
    """Sidecar written next to every exported model (``<artifact>.meta.json``)."""

    model_name: str
    model_version: str
    task: Literal["detect", "obb", "segment", "asr", "vad", "llm", "embedding"]
    format: Literal["onnx", "tflite", "ncnn", "engine", "gguf", "pt"]
    precision: Precision
    input_shape: list[int]
    layout: Layout = "NCHW"
    input_dtype: Literal["float32", "uint8", "int8", "float16"] = "float32"
    output_format: OutputFormat | None = None
    boxes_normalized: bool = False
    class_names: list[str] = Field(default_factory=list)
    source_checkpoint: str
    source_sha256: str | None = None
    sha256: str
    size_bytes: int
    exporter: dict[str, str] = Field(default_factory=dict)
    calibration: dict[str, Any] | None = None
    license: str
    created_at: str = Field(default_factory=utc_now)


class RuntimeInfo(_Model):
    runtime: str
    runtime_version: str
    provider: str
    device: str
    precision: Precision
    input_shape: list[int]
    threads: int | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class DeviceMetrics(_Model):
    """Point-in-time device health. ``None`` means "not measurable here"."""

    cpu_percent: float | None = None
    ram_used_mb: float | None = None
    ram_total_mb: float | None = None
    process_rss_mb: float | None = None
    gpu_percent: float | None = None
    gpu_mem_used_mb: float | None = None
    temperature_c: float | None = None
    throttled: bool | None = None
    power_w: float | None = None


class InferenceResult(_Model):
    model_name: str
    model_version: str
    runtime: str
    device: str
    precision: Precision
    input_shape: list[int]
    inference_latency_ms: float
    preprocess_latency_ms: float
    postprocess_latency_ms: float
    detections: list[Detection] = Field(default_factory=list)
    output: dict[str, Any] | None = None
    timestamp: str = Field(default_factory=utc_now)


class LatencyStats(_Model):
    median_ms: float
    p90_ms: float
    p95_ms: float
    mean_ms: float
    min_ms: float
    max_ms: float


class BenchmarkRecord(_Model):
    """One recorded run on named hardware (spec section 13).

    Nothing in any UI or document may show a performance number that does not
    come from one of these records. Fields that could not be measured are
    ``None`` and must be displayed as "not measured", never estimated.
    """

    schema_version: Literal[1] = 1
    record_id: str
    project: str
    kind: Literal["model_only", "end_to_end", "sustained"]
    is_desktop_twin: bool = False

    device: str
    soc: str | None = None
    ram_gb: float | None = None
    os: str
    os_version: str

    runtime: str
    runtime_version: str
    provider: str
    threads: int | None = None

    model_name: str
    model_version: str
    artifact_sha256: str | None = None
    artifact_size_bytes: int | None = None
    precision: Precision
    input_desc: str

    warmup_iterations: int
    measured_iterations: int
    duration_s: float | None = None

    latency: LatencyStats
    preprocess: LatencyStats | None = None
    postprocess: LatencyStats | None = None
    throughput: float | None = None
    throughput_unit: Literal["fps", "rtf", "tokens_per_s"] | None = None

    peak_rss_mb: float | None = None
    peak_gpu_mem_mb: float | None = None
    power_w: float | None = None
    temperature_start_c: float | None = None
    temperature_end_c: float | None = None
    throttling_observed: bool | None = None
    ambient_notes: str | None = None

    accuracy: dict[str, float] = Field(default_factory=dict)
    accuracy_dataset: str | None = None

    notes: str | None = None
    recorded_at: str = Field(default_factory=utc_now)


class AccuracyRecord(_Model):
    """Accuracy of one exported artifact on a frozen dataset split.

    Kept apart from latency records because it is a property of the artifact,
    not of the device. UIs join the two on ``artifact_sha256``.
    """

    schema_version: Literal[1] = 1
    artifact: str
    artifact_sha256: str
    model_name: str
    model_version: str
    format: str
    precision: Precision
    imgsz: int
    dataset: str
    dataset_images: int
    metrics: dict[str, float]
    evaluator: dict[str, str] = Field(default_factory=dict)
    evaluated_on: str
    recorded_at: str = Field(default_factory=utc_now)


def export_json_schemas(out_dir: str | None = None) -> None:
    """Write JSON Schema files consumed by the Kotlin and TypeScript mirrors."""
    target = Path(out_dir) if out_dir else Path(__file__).resolve().parents[1] / "schemas"
    target.mkdir(parents=True, exist_ok=True)
    for model in (ArtifactMeta, InferenceResult, BenchmarkRecord, AccuracyRecord, DeviceMetrics, RuntimeInfo):
        path = target / f"{model.__name__}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
        print(f"wrote {path}")
