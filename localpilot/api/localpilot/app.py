"""LocalPilot API. Every route runs on this machine: retrieval, generation, speech and the action store."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import tempfile
import time
from collections import deque
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.benchmark.harness import load_records
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from .actions import ActionStore, WorkOrder
from .assistant import Assistant
from .llm import GenStats, Model
from .rag import Embedder, Index, corpus_files

ROOT = Path(os.environ.get("REPO_ROOT", ".")).resolve()
ART = ROOT / "artifacts/localpilot"
DATA = Path(os.environ.get("LP_DATA", ROOT / "localpilot/data"))
LLM_FILE = ART / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
THREADS = int(os.environ.get("LP_THREADS", "4"))
EVENT_SOURCES = {"sentineledge": ROOT / "sentineledge/data/events.db", "aeroscan": ROOT / "aeroscan/data/events.db"}


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class Note(BaseModel):
    note: str = Field(min_length=5, max_length=4000)


def create_app(model: Model | None = None, embedder: Embedder | None = None, min_score: float = 0.55) -> FastAPI:
    app = FastAPI(title="LocalPilot", version="0.1.0")
    DATA.mkdir(parents=True, exist_ok=True)
    state: dict = {"ready": False, "history": deque(maxlen=200)}

    def setup() -> None:
        emb = embedder or Embedder(ART / "bge-small-en-v1.5")
        index = Index(DATA / "index.db", emb)
        if not index.chunks:
            index.rebuild(corpus_files(ROOT), ROOT)
        m = model or Model(LLM_FILE, threads=THREADS)
        m.llm  # noqa: B018 - load now, not on the first question
        state.update(index=index, model=m, assistant=Assistant(index, m, min_score=min_score), actions=ActionStore(DATA / "actions.db"), ready=True)

    @app.on_event("startup")
    async def _startup() -> None:
        await asyncio.to_thread(setup)

    def need():
        if not state["ready"]:
            raise HTTPException(503, "models are still loading")
        return state

    def record(kind: str, stats: GenStats, retrieve_ms: float | None = None, abstained: bool = False) -> dict:
        row = {"at": time.time(), "kind": kind, "prompt_tokens": stats.prompt_tokens, "completion_tokens": stats.completion_tokens,
               "ttft_ms": round(stats.prompt_eval_ms, 1), "generate_ms": round(stats.generate_ms, 1), "total_ms": round(stats.total_ms, 1),
               "prompt_tps": round(stats.prompt_tps, 1) if stats.prompt_tps else None,
               "gen_tps": round(stats.gen_tps, 2) if stats.gen_tps else None, "retrieve_ms": retrieve_ms,
               "peak_rss_mb": round(stats.peak_rss_mb, 1) if stats.peak_rss_mb else None, "abstained": abstained}
        state["history"].append(row)
        return row

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok" if state["ready"] else "loading", "project": "localpilot", "internet_required": False,
                "documents": len({c.doc for c in state["index"].chunks}) if state["ready"] else 0}

    @app.get("/api/model")
    def model_info() -> dict:
        s = need()
        meta = artifact_io.load_meta(LLM_FILE) if LLM_FILE.exists() else None
        import llama_cpp
        return {
            "llm": {"name": meta.model_name if meta else "unknown", "source": meta.source_checkpoint if meta else None,
                    "quantization": "Q4_K_M (GGUF)", "sha256": meta.sha256 if meta else None, "size_bytes": meta.size_bytes if meta else None,
                    "license": meta.license if meta else None, "context": s["model"].n_ctx, "threads": s["model"].threads,
                    "runtime": f"llama.cpp via llama-cpp-python {llama_cpp.__version__}, CPU",
                    "load_ms": round(getattr(s["model"], "load_ms", 0), 1)},
            "embeddings": {"name": "bge-small-en-v1.5", "runtime": "onnxruntime CPU", "dim": 384},
            "speech": {"name": "faster-whisper tiny.en", "runtime": "CTranslate2 int8 CPU"},
            "index": {"chunks": len(s["index"].chunks), "documents": sorted({(c.doc, c.title, c.kind) for c in s["index"].chunks})},
        }

    @app.post("/api/chat")
    async def chat(body: Ask) -> EventSourceResponse:
        s = need()
        queue: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def work() -> None:
            for kind, payload in s["assistant"].stream(body.question):
                loop.call_soon_threadsafe(queue.put_nowait, (kind, payload))
            loop.call_soon_threadsafe(queue.put_nowait, None)

        loop.run_in_executor(None, work)

        async def events():
            while (item := await queue.get()) is not None:
                kind, payload = item
                if kind == "sources":
                    yield {"event": "sources", "data": json.dumps(payload)}
                elif kind == "token":
                    yield {"event": "token", "data": json.dumps(payload)}
                else:
                    ans = payload
                    metrics = record("chat", ans.stats, round(ans.retrieve_ms, 1), ans.abstained)
                    yield {"event": "done", "data": json.dumps({"text": ans.text, "cited": ans.cited, "abstained": ans.abstained,
                                                                 "reason": ans.reason, "metrics": metrics})}

        return EventSourceResponse(events())

    @app.post("/api/structured/work-order")
    async def work_order(body: Note) -> dict:
        """Turns a spoken or typed note into a work order. The grammar forces valid JSON for the schema; nothing runs yet."""
        s = need()
        from llama_cpp import LlamaGrammar

        grammar = LlamaGrammar.from_json_schema(json.dumps(WorkOrder.model_json_schema()), verbose=False)
        messages = [{"role": "system", "content": "Turn the technician's note into a work order. Use only facts from the note."},
                    {"role": "user", "content": body.note}]
        stats = GenStats()
        text = await asyncio.to_thread(lambda: "".join(s["model"].stream_chat(messages, max_tokens=256, grammar=grammar, stats=stats)))
        try:
            order = WorkOrder.model_validate_json(text)
        except ValueError as exc:
            raise HTTPException(422, f"the model output did not validate: {exc}") from None
        pid = s["actions"].propose(order)
        return {"proposal_id": pid, "work_order": order.model_dump(), "needs_confirmation": True,
                "metrics": record("work_order", stats)}

    @app.post("/api/actions/{pid}/confirm")
    def confirm(pid: str) -> dict:
        try:
            return need()["actions"].confirm(pid)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from None
        except TimeoutError as exc:
            raise HTTPException(410, str(exc)) from None

    @app.post("/api/actions/{pid}/cancel")
    def cancel(pid: str) -> dict:
        return {"cancelled": need()["actions"].cancel(pid)}

    @app.get("/api/work-orders")
    def work_orders() -> list[dict]:
        return need()["actions"].list()

    @app.post("/api/summarize/events")
    async def summarize(source: str = "sentineledge", limit: int = 40) -> dict:
        s = need()
        db = EVENT_SOURCES.get(source)
        if db is None or not db.exists():
            raise HTTPException(404, f"no local event store for {source}")
        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as con:
            rows = con.execute("SELECT ts, camera_id, type, details FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        lines = [f"{time.strftime('%H:%M:%S', time.localtime(r[0]))} {r[1]} {r[2]} {r[3]}" for r in rows]
        messages = [{"role": "system", "content": "Summarise these site events for a shift supervisor in 3 short bullet points. "
                     "Use only the events given; give counts, not guesses."},
                    {"role": "user", "content": "\n".join(lines) or "No events."}]
        stats = GenStats()
        text = await asyncio.to_thread(lambda: "".join(s["model"].stream_chat(messages, max_tokens=200, stats=stats)))
        return {"source": source, "events": len(rows), "summary": text.strip(), "metrics": record("summary", stats)}

    @app.post("/api/transcribe")
    async def transcribe(audio: UploadFile = File(...)) -> dict:
        from faster_whisper import WhisperModel

        if "asr" not in state:
            state["asr"] = WhisperModel(str(ART / "faster-whisper-tiny.en"), device="cpu", compute_type="int8", cpu_threads=THREADS)
        with tempfile.NamedTemporaryFile(suffix=Path(audio.filename or "a.wav").suffix) as f:
            f.write(await audio.read())
            f.flush()
            t0 = time.perf_counter()
            segs, info = await asyncio.to_thread(lambda: state["asr"].transcribe(f.name, beam_size=1, vad_filter=True))
            text = " ".join(s.text.strip() for s in segs)
        return {"text": text, "audio_s": round(info.duration, 2), "transcribe_ms": round((time.perf_counter() - t0) * 1000, 1)}

    @app.get("/api/metrics")
    def metrics() -> dict:
        return {"recent": list(state["history"])[-20:]}

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        res = ROOT / "docs/benchmark-results/localpilot"
        records = load_records(res) if res.exists() else []
        ev = res / "evaluation_twin.json"
        return {"twin": [json.loads(r.model_dump_json()) for r in records if r.is_desktop_twin],
                "evaluation": json.loads(ev.read_text()) if ev.exists() else None}

    return app


app = create_app()
