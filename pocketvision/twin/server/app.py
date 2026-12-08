"""PocketVision desktop twin backend.

Runs the same ``.tflite`` artifacts the Android app loads, through the shared
LiteRT adapter, on the development machine. The browser captures the camera
and streams JPEG frames over a WebSocket; containers cannot reach the host
camera themselves.

Everything this service reports is measured on the machine it runs on and is
stored and served as a *desktop twin* result, never as a device result.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import cv2
import numpy as np
from edge_shared import artifact as artifact_io
from edge_shared.adapter import InferenceAdapter, create_adapter
from edge_shared.benchmark.harness import load_records, run_model_benchmark, save_record
from edge_shared.schemas import AccuracyRecord, ArtifactMeta
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

PROJECT = "pocketvision"
ARTIFACTS = Path(os.environ.get("ARTIFACTS_DIR", "artifacts"))
RESULTS = Path(os.environ.get("RESULTS_DIR", "docs/benchmark-results"))
TWIN_DEVICE = os.environ.get("TWIN_DEVICE_NAME", "development machine (container)")
TWIN_NOTES = os.environ.get("TWIN_NOTES", "")
THREADS = int(os.environ.get("TWIN_THREADS", "4"))
DEFAULT_PREFERENCE = ("fp32", "fp16", "int8")
WARMUP_RUNS = 10  # the first answered frame must not be a cold call; the UI states this count
MAX_FRAME_BYTES = 8 * 1024 * 1024


class SelectModel(BaseModel):
    artifact: str


class ModelManager:
    """Owns the one loaded interpreter. Inference is serialised; LiteRT interpreters are not thread-safe."""

    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = artifacts_dir
        self.lock = threading.Lock()
        self.adapter: InferenceAdapter | None = None
        self.active: str | None = None

    def available(self) -> dict[str, ArtifactMeta]:
        found: dict[str, ArtifactMeta] = {}
        for path in sorted(self.artifacts_dir.glob("*.tflite")):
            try:
                found[path.name] = artifact_io.load_meta(path)
            except (FileNotFoundError, ValueError):
                continue  # an artifact without a valid sidecar is not offered
        return found

    def default(self) -> str | None:
        models = self.available()
        for precision in DEFAULT_PREFERENCE:
            for name, meta in models.items():
                if meta.precision == precision:
                    return name
        return next(iter(models), None)

    def load(self, name: str) -> None:
        if name not in self.available():
            raise KeyError(name)
        adapter = create_adapter(self.artifacts_dir / name)
        adapter.load_model(self.artifacts_dir / name, {"threads": THREADS, "device_name": TWIN_DEVICE})
        adapter.warmup(WARMUP_RUNS)
        with self.lock:
            previous, self.adapter, self.active = self.adapter, adapter, name
        if previous is not None:
            previous.close()

    def ensure_loaded(self) -> None:
        if self.adapter is None:
            name = self.default()
            if name:
                self.load(name)

    def detect(self, bgr: np.ndarray, conf: float):
        with self.lock:
            if self.adapter is None:
                raise RuntimeError("no model is loaded")
            return self.adapter.detect(bgr, conf=conf)

    def close(self) -> None:
        with self.lock:
            if self.adapter is not None:
                self.adapter.close()
            self.adapter, self.active = None, None


def accuracy_for(results_dir: Path, artifact: str) -> AccuracyRecord | None:
    path = results_dir / "accuracy" / f"{artifact}.json"
    if not path.exists():
        return None
    return AccuracyRecord.model_validate_json(path.read_text())


def create_app(artifacts_dir: Path = ARTIFACTS, results_dir: Path = RESULTS) -> FastAPI:
    manager = ModelManager(artifacts_dir)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await asyncio.to_thread(manager.ensure_loaded)
        yield
        manager.close()

    app = FastAPI(title="PocketVision desktop twin", version="0.1.0", lifespan=lifespan)
    app.state.manager = manager

    def models_payload() -> dict:
        models = manager.available()
        runtime = manager.adapter.get_runtime_info() if manager.adapter else None
        return {
            "active": manager.active,
            "runtime": json.loads(runtime.model_dump_json()) if runtime else None,
            "models": [
                {
                    "artifact": name,
                    "meta": json.loads(meta.model_dump_json()),
                    "accuracy": (lambda a: json.loads(a.model_dump_json()) if a else None)(accuracy_for(results_dir, name)),
                }
                for name, meta in models.items()
            ],
        }

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "project": PROJECT, "twin": True, "active_model": manager.active,
                "models_available": len(manager.available())}

    @app.get("/api/models")
    def models() -> dict:
        return models_payload()

    @app.post("/api/model")
    async def select_model(body: SelectModel) -> dict:
        try:
            await asyncio.to_thread(manager.load, body.artifact)
        except KeyError:
            raise HTTPException(404, f"unknown artifact {body.artifact!r}") from None
        except ValueError as exc:  # checksum mismatch
            raise HTTPException(409, str(exc)) from None
        return models_payload()

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        directory = results_dir / PROJECT
        records = load_records(directory) if directory.exists() else []
        dump = lambda r: json.loads(r.model_dump_json())  # noqa: E731
        return {
            "device": [dump(r) for r in records if not r.is_desktop_twin],
            "twin": [dump(r) for r in records if r.is_desktop_twin],
        }

    @app.post("/api/benchmark")
    async def benchmark(warmup: int = 20, runs: int = 100) -> dict:
        if manager.adapter is None:
            raise HTTPException(409, "no model is loaded")
        if not (1 <= runs <= 2000 and 0 <= warmup <= 500):
            raise HTTPException(422, "runs must be 1..2000 and warmup 0..500")

        def work():
            with manager.lock:
                record = run_model_benchmark(
                    manager.adapter, project=PROJECT, warmup=warmup, runs=runs, is_desktop_twin=True,
                    device_override={"device": TWIN_DEVICE}, notes=TWIN_NOTES or None,
                )
            save_record(record, results_dir / PROJECT / "twin")
            return record

        record = await asyncio.to_thread(work)
        return json.loads(record.model_dump_json())

    @app.websocket("/ws/detect")
    async def detect(socket: WebSocket) -> None:
        await socket.accept()
        conf = 0.25
        frame_id = 0
        try:
            while True:
                message = await socket.receive()
                if message["type"] == "websocket.disconnect":
                    return
                if message.get("text") is not None:
                    try:
                        config = json.loads(message["text"])
                        if config.get("type") == "config":
                            conf = float(min(max(config.get("conf", conf), 0.01), 0.99))
                    except (ValueError, TypeError):
                        await socket.send_json({"error": "config messages must be JSON like {\"type\":\"config\",\"conf\":0.25}"})
                    continue
                data = message.get("bytes")
                if not data:
                    continue
                received = time.perf_counter()
                frame_id += 1
                if len(data) > MAX_FRAME_BYTES:
                    await socket.send_json({"error": "frame larger than 8 MB; send a smaller JPEG"})
                    continue
                bgr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
                if bgr is None:
                    await socket.send_json({"error": "the frame is not a decodable JPEG or PNG"})
                    continue
                decode_ms = (time.perf_counter() - received) * 1e3
                try:
                    result = await asyncio.to_thread(manager.detect, bgr, conf)
                except RuntimeError as exc:
                    await socket.send_json({"error": str(exc)})
                    continue
                await socket.send_text(json.dumps({
                    "frame_id": frame_id,
                    "result": json.loads(result.model_dump_json()),
                    "decode_ms": decode_ms,
                    "server_total_ms": (time.perf_counter() - received) * 1e3,
                }))
        except WebSocketDisconnect:
            return

    return app


app = create_app()
