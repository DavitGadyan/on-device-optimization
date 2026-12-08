from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..adapter import InferenceAdapter
from ..schemas import RuntimeInfo


class TensorRTAdapter(InferenceAdapter):
    """TensorRT engine on NVIDIA Jetson.

    Engines are tied to the exact GPU, TensorRT and JetPack they were built
    with, so they are built on the target by ``sentineledge/deploy/jetson``.
    Uses pycuda-free execution through ``torch`` CUDA tensors when available,
    otherwise ``cuda-python``; both ship in the Jetson container images.
    """

    runtime_name = "tensorrt"

    def _load(self, path: Path, config: dict[str, Any]) -> None:
        import tensorrt as trt
        import torch

        self._trt, self._torch = trt, torch
        logger = trt.Logger(trt.Logger.WARNING)
        data = path.read_bytes()
        # Ultralytics-built engines carry a length-prefixed JSON header; skip it.
        try:
            header_len = int.from_bytes(data[:4], "little")
            if 0 < header_len < 65536 and data[4 : 4 + 1] == b"{":
                data = data[4 + header_len :]
        except ValueError:
            pass
        self.engine = trt.Runtime(logger).deserialize_cuda_engine(data)
        if self.engine is None:
            raise RuntimeError(f"could not deserialize {path}; was it built on this device and TensorRT version?")
        self.context = self.engine.create_execution_context()
        names = [self.engine.get_tensor_name(i) for i in range(self.engine.num_io_tensors)]
        self.input_name = next(n for n in names if self.engine.get_tensor_mode(n) == trt.TensorIOMode.INPUT)
        self.output_names = [n for n in names if n != self.input_name]
        self._buffers = {}
        for name in names:
            shape = tuple(self.engine.get_tensor_shape(name))
            dtype = torch.from_numpy(np.empty(0, dtype=trt.nptype(self.engine.get_tensor_dtype(name)))).dtype
            self._buffers[name] = torch.empty(shape, dtype=dtype, device="cuda")
            self.context.set_tensor_address(name, self._buffers[name].data_ptr())
        self.output_name = max(self.output_names, key=lambda n: self._buffers[n].numel())

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        buf = self._buffers[self.input_name]
        buf.copy_(self._torch.from_numpy(input_tensor).to(buf.dtype))
        self.context.execute_async_v3(self._torch.cuda.current_stream().cuda_stream)
        self._torch.cuda.synchronize()
        return self._buffers[self.output_name].float().cpu().numpy()

    def get_runtime_info(self) -> RuntimeInfo:
        meta = self._require_meta()
        return RuntimeInfo(
            runtime=self.runtime_name,
            runtime_version=self._trt.__version__,
            provider=f"CUDA ({self._torch.cuda.get_device_name(0)})",
            device=self.device_name,
            precision=meta.precision,
            input_shape=meta.input_shape,
        )

    def close(self) -> None:
        self._buffers.clear()
        self.context = None
        self.engine = None
