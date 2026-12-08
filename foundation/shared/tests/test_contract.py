import json

import numpy as np
import pytest
from edge_shared import artifact as artifact_io
from edge_shared.benchmark.harness import latency_stats, load_records, run_model_benchmark, save_record
from edge_shared.schemas import BenchmarkRecord, InferenceResult, export_json_schemas
from pydantic import ValidationError

REQUIRED_RESULT_FIELDS = {
    "model_name", "model_version", "runtime", "device", "precision", "input_shape",
    "inference_latency_ms", "preprocess_latency_ms", "postprocess_latency_ms", "detections", "timestamp",
}


def test_detect_returns_spec_inference_result(fake_adapter):
    frame = np.zeros((128, 128, 3), dtype=np.uint8)
    result = fake_adapter.detect(frame)
    assert isinstance(result, InferenceResult)
    assert REQUIRED_RESULT_FIELDS <= set(result.model_dump())
    assert result.device == "test-rig" and result.runtime == "fake"
    assert result.inference_latency_ms >= 1.0
    det = result.detections[0]
    # 128px frame into a 64px input is scale 0.5, so the 16..48 box maps to 32..96.
    assert (det.x1, det.y1, det.x2, det.y2) == pytest.approx((32, 32, 96, 96))
    assert det.class_name == "widget"


def test_checksum_mismatch_is_refused(fake_artifact):
    from conftest import FakeAdapter

    fake_artifact.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        FakeAdapter().load_model(fake_artifact)


def test_missing_sidecar_is_refused(tmp_path):
    from conftest import FakeAdapter

    orphan = tmp_path / "orphan.onnx"
    orphan.write_bytes(b"x")
    with pytest.raises(FileNotFoundError):
        FakeAdapter().load_model(orphan)


def test_directory_artifact_checksum_ignores_sidecar(tmp_path):
    model_dir = tmp_path / "m_ncnn_model"
    model_dir.mkdir()
    (model_dir / "model.param").write_text("p")
    (model_dir / "model.bin").write_bytes(b"b")
    before = artifact_io.sha256_path(model_dir)
    (model_dir / "artifact.meta.json").write_text("{}")
    assert artifact_io.sha256_path(model_dir) == before
    assert artifact_io.size_bytes(model_dir) == 2


def test_latency_stats_percentiles():
    stats = latency_stats(list(range(1, 101)))
    assert stats.median_ms == pytest.approx(50.5)
    assert stats.p90_ms == pytest.approx(90.1)
    assert stats.p95_ms == pytest.approx(95.05)
    assert (stats.min_ms, stats.max_ms) == (1, 100)
    with pytest.raises(ValueError):
        latency_stats([])


def test_benchmark_excludes_warmup_and_roundtrips(fake_adapter, tmp_path):
    record = run_model_benchmark(fake_adapter, project="unit", warmup=3, runs=25, is_desktop_twin=True)
    assert fake_adapter.calls == 28
    assert record.warmup_iterations == 3 and record.measured_iterations == 25
    assert record.kind == "model_only" and record.is_desktop_twin
    assert record.latency.min_ms >= 1.0 and record.latency.p95_ms >= record.latency.median_ms
    assert record.throughput_unit == "fps" and 0 < record.throughput < 1000
    assert record.artifact_sha256 == fake_adapter.meta.sha256
    assert record.accuracy == {}  # never filled by a latency run
    path = save_record(record, tmp_path / "unit")
    assert load_records(tmp_path)[0] == record
    assert json.loads(path.read_text())["schema_version"] == 1


def test_sustained_run_stops_on_duration(fake_adapter):
    record = run_model_benchmark(fake_adapter, project="unit", warmup=1, duration_s=0.2)
    assert record.kind == "sustained"
    assert 0.2 <= record.duration_s < 1.0 and record.measured_iterations > 10


def test_record_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        BenchmarkRecord.model_validate({"fps_estimate": 30})


def test_json_schemas_export(tmp_path):
    export_json_schemas(str(tmp_path))
    schema = json.loads((tmp_path / "BenchmarkRecord.schema.json").read_text())
    assert {"device", "runtime_version", "warmup_iterations", "latency"} <= set(schema["required"])
