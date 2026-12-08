from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..adapter import InferenceAdapter
from ..schemas import RuntimeInfo


class NcnnAdapter(InferenceAdapter):
    """NCNN on ARM CPU (NEON). The artifact is a directory with ``*.param`` and ``*.bin``."""

    runtime_name = "ncnn"

    def _load(self, path: Path, config: dict[str, Any]) -> None:
        import ncnn

        self._ncnn = ncnn
        self.threads = int(config.get("threads") or 4)
        self.net = ncnn.Net()
        self.net.opt.num_threads = self.threads
        self.net.opt.use_vulkan_compute = bool(config.get("vulkan", False))
        param = next(path.glob("*.param"))
        self.net.load_param(str(param))
        self.net.load_model(str(param.with_suffix(".bin")))
        self.input_name = config.get("input_name", "in0")
        self.output_name = config.get("output_name", "out0")

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        with self.net.create_extractor() as ex:
            ex.input(self.input_name, self._ncnn.Mat(np.ascontiguousarray(input_tensor[0])).clone())
            _, out = ex.extract(self.output_name)
            return np.array(out)[None]

    def get_runtime_info(self) -> RuntimeInfo:
        meta = self._require_meta()
        return RuntimeInfo(
            runtime=self.runtime_name,
            runtime_version=getattr(self._ncnn, "__version__", "unknown"),
            provider="Vulkan" if self.net.opt.use_vulkan_compute else "CPU",
            device=self.device_name,
            precision=meta.precision,
            input_shape=meta.input_shape,
            threads=self.threads,
        )
