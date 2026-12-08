"""The inference contract every runtime adapter implements (spec section 11)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np

from . import artifact as artifact_io
from .device_metrics import read_device_metrics
from .postprocessing import decode_detections
from .preprocessing import preprocess_bgr
from .schemas import ArtifactMeta, DeviceMetrics, InferenceResult, RuntimeInfo


class InferenceAdapter(ABC):
    """load_model / warmup / infer / get_runtime_info / get_device_metrics / close."""

    runtime_name: str = "unknown"

    def __init__(self) -> None:
        self.meta: ArtifactMeta | None = None
        self.device_name: str = "unknown"
        self.input_quant: tuple[float, int] | None = None
        self.output_quant: tuple[float, int] | None = None

    # -- contract -----------------------------------------------------------
    def load_model(self, model_artifact: str | Path, runtime_config: dict[str, Any] | None = None) -> None:
        config = dict(runtime_config or {})
        self.meta = artifact_io.verify(model_artifact) if config.pop("verify", True) else artifact_io.load_meta(model_artifact)
        self.device_name = config.pop("device_name", self.device_name)
        self._load(Path(model_artifact), config)

    def warmup(self, iterations: int = 10) -> None:
        x = self.dummy_input()
        for _ in range(iterations):
            self.infer(x)

    @abstractmethod
    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        """Run the model on an already-preprocessed tensor; return the primary output."""

    @abstractmethod
    def get_runtime_info(self) -> RuntimeInfo: ...

    def get_device_metrics(self) -> DeviceMetrics:
        return read_device_metrics()

    def close(self) -> None:  # noqa: B027 - optional hook
        pass

    # -- runtime specific ---------------------------------------------------
    @abstractmethod
    def _load(self, path: Path, config: dict[str, Any]) -> None: ...

    # -- helpers shared by all runtimes --------------------------------------
    def _require_meta(self) -> ArtifactMeta:
        if self.meta is None:
            raise RuntimeError("load_model() has not been called")
        return self.meta

    def input_hw(self) -> tuple[int, int]:
        shape = self._require_meta().input_shape
        return (shape[2], shape[3]) if self._require_meta().layout == "NCHW" else (shape[1], shape[2])

    def dummy_input(self) -> np.ndarray:
        meta = self._require_meta()
        rng = np.random.default_rng(0)
        if meta.input_dtype in ("uint8", "int8"):
            info = np.iinfo(meta.input_dtype)
            return rng.integers(info.min, info.max, size=meta.input_shape, dtype=meta.input_dtype)
        return rng.random(meta.input_shape, dtype=np.float32).astype(meta.input_dtype)

    def detect(self, bgr: np.ndarray, conf: float = 0.25, iou: float = 0.45) -> InferenceResult:
        """Full camera-frame path with per-stage timing."""
        meta = self._require_meta()
        h, w = self.input_hw()
        t0 = time.perf_counter()
        tensor, info = preprocess_bgr(bgr, w, h, meta.layout, meta.input_dtype, self.input_quant)
        t1 = time.perf_counter()
        output = self.infer(tensor)
        t2 = time.perf_counter()
        detections = decode_detections(
            output,
            info,
            meta.class_names,
            output_format=meta.output_format or "e2e",
            boxes_normalized=meta.boxes_normalized,
            conf_threshold=conf,
            iou_threshold=iou,
            quant=self.output_quant,
        )
        t3 = time.perf_counter()
        return InferenceResult(
            model_name=meta.model_name,
            model_version=meta.model_version,
            runtime=self.runtime_name,
            device=self.device_name,
            precision=meta.precision,
            input_shape=meta.input_shape,
            preprocess_latency_ms=(t1 - t0) * 1e3,
            inference_latency_ms=(t2 - t1) * 1e3,
            postprocess_latency_ms=(t3 - t2) * 1e3,
            detections=detections,
        )


def create_adapter(artifact: str | Path) -> InferenceAdapter:
    """Pick the adapter from the artifact sidecar's format."""
    fmt = artifact_io.load_meta(artifact).format
    if fmt == "onnx":
        from .adapters.onnxrt import OnnxRuntimeAdapter

        return OnnxRuntimeAdapter()
    if fmt == "tflite":
        from .adapters.litert import LiteRTAdapter

        return LiteRTAdapter()
    if fmt == "ncnn":
        from .adapters.ncnn_rt import NcnnAdapter

        return NcnnAdapter()
    if fmt == "engine":
        from .adapters.tensorrt_rt import TensorRTAdapter

        return TensorRTAdapter()
    raise ValueError(f"no adapter for artifact format {fmt!r}")
