from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..adapter import InferenceAdapter
from ..schemas import RuntimeInfo


class OnnxRuntimeAdapter(InferenceAdapter):
    """ONNX Runtime. ``providers`` in the config selects CPU / CUDA / QNN / TensorRT EPs."""

    runtime_name = "onnxruntime"

    def _load(self, path: Path, config: dict[str, Any]) -> None:
        import onnxruntime as ort

        self._ort = ort
        options = ort.SessionOptions()
        self.threads = config.get("threads")
        if self.threads:
            options.intra_op_num_threads = int(self.threads)
        requested = config.get("providers") or ["CPUExecutionProvider"]
        available = set(ort.get_available_providers())
        missing = [p if isinstance(p, str) else p[0] for p in requested if (p if isinstance(p, str) else p[0]) not in available]
        if missing:
            raise RuntimeError(f"execution providers not available in this build: {missing}; have {sorted(available)}")
        self.session = ort.InferenceSession(str(path), sess_options=options, providers=requested)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        return self.session.run([self.output_name], {self.input_name: input_tensor})[0]

    def get_runtime_info(self) -> RuntimeInfo:
        meta = self._require_meta()
        return RuntimeInfo(
            runtime=self.runtime_name,
            runtime_version=self._ort.__version__,
            provider=self.session.get_providers()[0],
            device=self.device_name,
            precision=meta.precision,
            input_shape=meta.input_shape,
            threads=self.threads,
            extra={"active_providers": self.session.get_providers()},
        )
