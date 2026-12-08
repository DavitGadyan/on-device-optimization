import time
from pathlib import Path

import numpy as np
import pytest
from edge_shared import artifact as artifact_io
from edge_shared.adapter import InferenceAdapter
from edge_shared.schemas import ArtifactMeta, RuntimeInfo


class FakeAdapter(InferenceAdapter):
    """Deterministic stand-in runtime: sleeps ~1 ms and returns one fixed detection."""

    runtime_name = "fake"

    def _load(self, path: Path, config):
        self.calls = 0
        self.closed = False

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        self.calls += 1
        time.sleep(0.001)
        out = np.zeros((1, 300, 6), dtype=np.float32)
        out[0, 0] = [16, 16, 48, 48, 0.9, 0]
        return out

    def get_runtime_info(self) -> RuntimeInfo:
        return RuntimeInfo(
            runtime="fake", runtime_version="0", provider="CPU", device=self.device_name,
            precision=self.meta.precision, input_shape=self.meta.input_shape, threads=1,
        )

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def fake_artifact(tmp_path: Path) -> Path:
    path = tmp_path / "fake.onnx"
    path.write_bytes(b"not a real model")
    artifact_io.write_meta(
        path,
        ArtifactMeta(
            model_name="fake-det", model_version="test", task="detect", format="onnx", precision="fp32",
            input_shape=[1, 3, 64, 64], output_format="e2e", class_names=["widget"],
            source_checkpoint="none", sha256=artifact_io.sha256_path(path),
            size_bytes=artifact_io.size_bytes(path), license="test-only",
        ),
    )
    return path


@pytest.fixture
def fake_adapter(fake_artifact: Path) -> FakeAdapter:
    adapter = FakeAdapter()
    adapter.load_model(fake_artifact, {"device_name": "test-rig"})
    return adapter
