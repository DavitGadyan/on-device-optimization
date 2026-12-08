from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..adapter import InferenceAdapter
from ..schemas import RuntimeInfo


def _quant(detail: dict) -> tuple[float, int] | None:
    scale, zero_point = detail.get("quantization", (0.0, 0))
    return (float(scale), int(zero_point)) if scale else None


class LiteRTAdapter(InferenceAdapter):
    """LiteRT (TensorFlow Lite) interpreter, CPU/XNNPACK. Same ``.tflite`` the Android app loads."""

    runtime_name = "litert"

    def _load(self, path: Path, config: dict[str, Any]) -> None:
        try:
            import ai_edge_litert
            from ai_edge_litert import interpreter as lite

            self._version = getattr(ai_edge_litert, "__version__", "unknown")
            interpreter_cls = lite.Interpreter
        except ImportError:  # fall back to the TensorFlow-bundled interpreter
            import tensorflow as tf

            self._version = f"tensorflow-{tf.__version__}"
            interpreter_cls = tf.lite.Interpreter
        self.threads = int(config.get("threads") or 4)
        self.interpreter = interpreter_cls(model_path=str(path), num_threads=self.threads)
        self.interpreter.allocate_tensors()
        self._in = self.interpreter.get_input_details()[0]
        outputs = self.interpreter.get_output_details()
        self._out = max(outputs, key=lambda d: int(np.prod(d["shape"])))
        self.input_quant = _quant(self._in)
        self.output_quant = _quant(self._out)

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        self.interpreter.set_tensor(self._in["index"], input_tensor)
        self.interpreter.invoke()
        return self.interpreter.get_tensor(self._out["index"])

    def get_runtime_info(self) -> RuntimeInfo:
        meta = self._require_meta()
        return RuntimeInfo(
            runtime=self.runtime_name,
            runtime_version=self._version,
            provider="CPU (XNNPACK)",
            device=self.device_name,
            precision=meta.precision,
            input_shape=meta.input_shape,
            threads=self.threads,
            extra={"input_dtype": str(self._in["dtype"].__name__), "output_dtype": str(self._out["dtype"].__name__)},
        )
