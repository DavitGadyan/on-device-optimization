"""API contract tests for the twin backend, using a stand-in runtime."""

import json
import time
from pathlib import Path

import app as twin
import cv2
import numpy as np
import pytest
from edge_shared import artifact as artifact_io
from edge_shared.adapter import InferenceAdapter
from edge_shared.schemas import AccuracyRecord, ArtifactMeta, RuntimeInfo
from fastapi.testclient import TestClient


class FakeAdapter(InferenceAdapter):
    runtime_name = "litert"

    def _load(self, path: Path, config):
        self.threads = config.get("threads")

    def infer(self, input_tensor: np.ndarray) -> np.ndarray:
        time.sleep(0.001)
        out = np.zeros((1, 300, 6), dtype=np.float32)
        out[0, 0] = [16, 16, 48, 48, 0.9, 0]
        out[0, 1] = [20, 20, 40, 40, 0.3, 1]
        return out

    def get_runtime_info(self) -> RuntimeInfo:
        return RuntimeInfo(runtime="litert", runtime_version="test", provider="CPU (XNNPACK)", device=self.device_name,
                           precision=self.meta.precision, input_shape=self.meta.input_shape, threads=self.threads)


def write_artifact(directory: Path, name: str, precision: str) -> Path:
    path = directory / name
    path.write_bytes(f"model-{precision}".encode())
    artifact_io.write_meta(path, ArtifactMeta(
        model_name="yolo26n", model_version="yolo26n-test", task="detect", format="tflite", precision=precision,
        input_shape=[1, 64, 64, 3], layout="NHWC", output_format="e2e", class_names=["widget", "gadget"],
        source_checkpoint="yolo26n.pt", sha256=artifact_io.sha256_path(path), size_bytes=artifact_io.size_bytes(path),
        license="test-only",
    ))
    return path


@pytest.fixture
def client(tmp_path, monkeypatch):
    artifacts, results = tmp_path / "artifacts", tmp_path / "results"
    artifacts.mkdir()
    (results / "accuracy").mkdir(parents=True)
    fp32 = write_artifact(artifacts, "yolo26n_640_fp32.tflite", "fp32")
    write_artifact(artifacts, "yolo26n_640_int8.tflite", "int8")
    (artifacts / "orphan.tflite").write_bytes(b"no sidecar")
    (results / "accuracy" / f"{fp32.name}.json").write_text(AccuracyRecord(
        artifact=fp32.name, artifact_sha256=artifact_io.sha256_path(fp32), model_name="yolo26n",
        model_version="yolo26n-test", format="tflite", precision="fp32", imgsz=64, dataset="unit", dataset_images=2,
        metrics={"mAP50": 0.5, "mAP50-95": 0.4}, evaluated_on="test",
    ).model_dump_json())
    monkeypatch.setattr(twin, "create_adapter", lambda _path: FakeAdapter())
    with TestClient(twin.create_app(artifacts, results)) as c:
        c.artifacts, c.results = artifacts, results
        yield c


def jpeg(width=128, height=128) -> bytes:
    ok, buf = cv2.imencode(".jpg", np.full((height, width, 3), 127, np.uint8))
    assert ok
    return buf.tobytes()


def test_health_and_default_model_prefers_fp32(client):
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "project": "pocketvision", "twin": True,
                    "active_model": "yolo26n_640_fp32.tflite", "models_available": 2}


def test_models_lists_only_artifacts_with_sidecars_and_joins_accuracy(client):
    body = client.get("/api/models").json()
    assert [m["artifact"] for m in body["models"]] == ["yolo26n_640_fp32.tflite", "yolo26n_640_int8.tflite"]
    assert body["models"][0]["accuracy"]["metrics"]["mAP50-95"] == 0.4
    assert body["models"][1]["accuracy"] is None  # not evaluated is reported as absent, not zero
    assert body["runtime"]["provider"] == "CPU (XNNPACK)" and body["runtime"]["threads"] == 4


def test_select_model_and_errors(client):
    body = client.post("/api/model", json={"artifact": "yolo26n_640_int8.tflite"}).json()
    assert body["active"] == "yolo26n_640_int8.tflite" and body["runtime"]["precision"] == "int8"
    assert client.post("/api/model", json={"artifact": "nope.tflite"}).status_code == 404
    (client.artifacts / "yolo26n_640_fp32.tflite").write_bytes(b"tampered")
    assert client.post("/api/model", json={"artifact": "yolo26n_640_fp32.tflite"}).status_code == 409


def test_detect_socket_returns_inference_result_in_frame_pixels(client):
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_bytes(jpeg())
        message = json.loads(ws.receive_text())
        assert message["frame_id"] == 1
        assert message["decode_ms"] >= 0 and message["server_total_ms"] >= message["result"]["inference_latency_ms"]
        dets = message["result"]["detections"]
        assert [d["class_name"] for d in dets] == ["widget", "gadget"]
        # 128 px frame into a 64 px input: the 16..48 box maps back to 32..96.
        assert [dets[0][k] for k in ("x1", "y1", "x2", "y2")] == pytest.approx([32, 32, 96, 96])
        assert message["result"]["runtime"] == "litert" and message["result"]["precision"] == "fp32"


def test_detect_socket_applies_confidence_config(client):
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_text(json.dumps({"type": "config", "conf": 0.5}))
        ws.send_bytes(jpeg())
        dets = json.loads(ws.receive_text())["result"]["detections"]
        assert [d["class_name"] for d in dets] == ["widget"]


def test_detect_socket_rejects_garbage_and_keeps_serving(client):
    with client.websocket_connect("/ws/detect") as ws:
        ws.send_bytes(b"not an image")
        assert "not a decodable" in json.loads(ws.receive_text())["error"]
        ws.send_text("{broken")
        assert "config messages" in json.loads(ws.receive_text())["error"]
        ws.send_bytes(jpeg())
        assert "result" in json.loads(ws.receive_text())


def test_benchmark_is_saved_and_served_as_twin_never_device(client):
    assert client.get("/api/benchmarks").json() == {"device": [], "twin": []}
    record = client.post("/api/benchmark", params={"warmup": 2, "runs": 10}).json()
    assert record["is_desktop_twin"] is True and record["measured_iterations"] == 10
    assert record["warmup_iterations"] == 2 and record["latency"]["median_ms"] >= 1.0
    saved = list((client.results / "pocketvision" / "twin").glob("*.json"))
    assert len(saved) == 1
    body = client.get("/api/benchmarks").json()
    assert body["device"] == [] and body["twin"][0]["record_id"] == record["record_id"]
    assert client.post("/api/benchmark", params={"runs": 0}).status_code == 422
