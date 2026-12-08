"""EdgeVoice desktop twin: browser microphone -> WebSocket (16 kHz PCM16) -> VAD + Whisper (ONNX Runtime) -> commands."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

import numpy as np
from edge_shared import artifact as artifact_io
from edge_shared.benchmark.harness import load_records
from edgevoice_core.asr import WhisperOnnx
from edgevoice_core.intents import INTENTS, CommandSession
from edgevoice_core.stream import StreamingTranscriber
from edgevoice_core.vad import Segmenter, SegmenterConfig, SileroVad
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

ROOT = Path(os.environ.get("REPO_ROOT", ".")).resolve()
ART = ROOT / "artifacts/edgevoice"
RESULTS = ROOT / "docs/benchmark-results/edgevoice"
SENTINEL_DB = ROOT / "sentineledge/data/events.db"
THREADS = int(os.environ.get("TWIN_THREADS", "2"))
DEVICE = os.environ.get("TWIN_DEVICE_NAME", "desktop twin")


class Settings(BaseModel):
    precision: str = Field("int8", pattern="^(fp32|int8)$")
    vad: bool = True
    partial_every_s: float = Field(1.0, ge=0.3, le=5)
    min_silence_ms: int = Field(320, ge=100, le=2000)


class Engine:
    """One Whisper model shared by all sockets; decoding is serialised (ONNX sessions are used one call at a time)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.settings = Settings()
        self.asr: WhisperOnnx | None = None
        self.loaded: str | None = None

    def load(self, precision: str) -> None:
        enc, dec = ART / f"whisper_tiny_en_encoder_{precision}.onnx", ART / f"whisper_tiny_en_decoder_{precision}.onnx"
        artifact_io.verify(enc)  # refuses a model whose bytes do not match the sidecar
        artifact_io.verify(dec)
        asr = WhisperOnnx(enc, dec, ART / "whisper_tokenizer.json", ART / "mel_filters_80x201.npy", threads=THREADS)
        asr.transcribe(np.zeros(16000, np.float32))
        with self.lock:
            self.asr, self.loaded = asr, precision

    def models(self) -> list[dict]:
        out = []
        for prec in ("fp32", "int8"):
            parts = {}
            for part in ("encoder", "decoder"):
                p = ART / f"whisper_tiny_en_{part}_{prec}.onnx"
                if p.exists():
                    m = artifact_io.load_meta(p)
                    parts[part] = {"size_bytes": m.size_bytes, "sha256": m.sha256, "version": m.model_version}
            if parts:
                out.append({"precision": prec, **parts})
        return out


class Actions:
    """Deterministic local actions. The language model never touches these; the command layer calls them."""

    def __init__(self) -> None:
        self.recording_since: float | None = None
        self.process = "running"
        self.notes: list[str] = []

    def run(self, name: str) -> str:
        if name == "start_recording":
            if self.recording_since:
                return "Already recording."
            self.recording_since = time.time()
            return "Recording started. Transcripts are kept on this machine."
        if name == "stop_recording":
            if not self.recording_since:
                return "Nothing is being recorded."
            secs = time.time() - self.recording_since
            self.recording_since = None
            return f"Recording stopped after {secs:.0f} s; {len(self.notes)} transcript lines kept."
        if name == "show_last_inspection":
            if not SENTINEL_DB.exists():
                return "No inspection records on this machine."
            with sqlite3.connect(f"file:{SENTINEL_DB}?mode=ro", uri=True) as con:
                row = con.execute("SELECT ts, camera_id, type, details FROM events ORDER BY id DESC LIMIT 1").fetchone()
            if not row:
                return "The inspection log is empty."
            details = json.loads(row[3])
            where = details.get("zone") or details.get("line") or row[1]
            return f"Last SentinelEdge event: {row[2].replace('_', ' ')} at {where}, {time.strftime('%H:%M:%S', time.localtime(row[0]))}."
        if name == "count_boxes":
            return "Box counting runs in PocketVision on the phone; no PocketVision device is connected to this twin."
        if name == "translate_sentence":
            return "Translation needs a multilingual model. Whisper tiny.en is English-only, so this command is refused."
        if name == "stop_process":
            self.process = "stopped"
            return "Process stopped (simulated machine state on this twin)."
        return "No action is defined for this command."


def create_app() -> FastAPI:
    app = FastAPI(title="EdgeVoice desktop twin", version="0.1.0")
    engine = Engine()
    actions = Actions()

    @app.on_event("startup")
    async def _load() -> None:
        await asyncio.to_thread(engine.load, engine.settings.precision)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok" if engine.asr else "loading", "project": "edgevoice", "twin": True, "model": engine.loaded,
                "internet_required": False}

    @app.get("/api/diagnostics")
    def diagnostics() -> dict:
        asr = engine.asr
        s = engine.settings
        return {
            "device": DEVICE, "runtime": "onnxruntime", "providers": asr.providers if asr else [],
            "qnn": "not available on this machine: the QNN execution provider needs a Qualcomm Snapdragon device",
            "precision": engine.loaded, "threads": THREADS, "settings": s.model_dump(),
            "audio": {"sample_rate": 16000, "format": "PCM16 mono", "vad_frame_ms": 32},
            "commands": [{"name": i.name, "label": i.label, "confirm": i.confirm, "phrases": list(i.phrases)} for i in INTENTS],
            "thresholds": {"accept": CommandSession().accept, "clarify": CommandSession().clarify,
                           "margin": CommandSession().margin, "confirm_window_s": CommandSession().confirm_window_s},
            "actions": {"recording": actions.recording_since is not None, "process": actions.process},
            "models": engine.models(),
        }

    @app.put("/api/settings")
    async def put_settings(body: Settings) -> dict:
        if body.precision != engine.loaded:
            await asyncio.to_thread(engine.load, body.precision)
        engine.settings = body
        return body.model_dump()

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        records = load_records(RESULTS) if RESULTS.exists() else []
        ev = RESULTS / "evaluation_twin.json"
        dump = lambda r: json.loads(r.model_dump_json())  # noqa: E731
        return {"twin": [dump(r) for r in records if r.is_desktop_twin], "device": [dump(r) for r in records if not r.is_desktop_twin],
                "evaluation": json.loads(ev.read_text()) if ev.exists() else None}

    @app.websocket("/ws/audio")
    async def audio(ws: WebSocket) -> None:
        await ws.accept()
        if engine.asr is None:
            await ws.send_json({"kind": "error", "message": "The model is still loading."})
            await ws.close()
            return
        s = engine.settings
        seg = Segmenter(SileroVad(str(ART / "silero_vad.onnx")) if s.vad else None, SegmenterConfig(min_silence_ms=s.min_silence_ms))
        stream = StreamingTranscriber(engine.asr, seg, partial_every_s=s.partial_every_s)
        session = CommandSession()
        received = 0
        try:
            while True:
                msg = await ws.receive()
                if msg["type"] == "websocket.disconnect":
                    return
                if msg.get("text"):
                    if json.loads(msg["text"]).get("type") == "flush":
                        events = await asyncio.to_thread(stream.flush)
                    else:
                        continue
                else:
                    pcm = np.frombuffer(msg["bytes"], dtype="<i2").astype(np.float32) / 32768.0
                    received += len(pcm)

                    def work(p=pcm):
                        with engine.lock:
                            return stream.push(p)

                    events = await asyncio.to_thread(work)
                for ev in events:
                    out = {"kind": ev.kind, "text": ev.text, "audio_start_s": round(ev.audio_start_s, 2),
                           "audio_end_s": round(ev.audio_end_s, 2), "compute_ms": round(ev.compute_ms, 1),
                           "stream_s": round(received / 16000, 2)}
                    if ev.result:
                        out["timings_ms"] = {k: round(v, 1) for k, v in ev.result.timings_ms.items()}
                        out["confidence"] = round(float(np.exp(ev.result.avg_logprob)), 3)
                        out["rtf"] = round(ev.result.rtf, 3)
                    await ws.send_json(out)
                    if ev.kind == "final" and ev.text:
                        if actions.recording_since:
                            actions.notes.append(ev.text)
                        t_intent = time.perf_counter()
                        d = session.handle(ev.text)
                        intent_ms = (time.perf_counter() - t_intent) * 1e3
                        result = actions.run(d.intent.name) if d.kind == "run" and d.intent else None
                        await ws.send_json({"kind": "decision", "decision": d.kind, "intent": d.intent.label if d.intent else None,
                                            "confidence": round(d.confidence, 3), "message": d.message, "action": result,
                                            "intent_ms": round(intent_ms, 3),
                                            "state": {"recording": actions.recording_since is not None, "process": actions.process}})
        except WebSocketDisconnect:
            return

    return app


app = create_app()
