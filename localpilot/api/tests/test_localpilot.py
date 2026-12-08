import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "localpilot/api"))

from localpilot import actions as actions_mod  # noqa: E402
from localpilot.actions import ActionStore, WorkOrder  # noqa: E402
from localpilot.assistant import NOT_FOUND, Assistant  # noqa: E402
from localpilot.llm import GenStats  # noqa: E402
from localpilot.rag import Index, chunk_file, corpus_files  # noqa: E402


class FakeEmbedder:
    """Bag-of-words vectors: enough to rank pages by shared words, deterministic (crc32, not the per-process hash()), no model download."""

    def embed(self, texts):
        out = np.zeros((len(texts), 384), np.float32)
        for i, t in enumerate(texts):
            for w in t.lower().replace("?", " ").replace(".", " ").split():
                out[i, zlib.crc32(w.encode()) % 384] += 1
        return out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-9)


class FakeModel:
    n_ctx, threads = 4096, 1
    llm = object()  # the app touches .llm at start-up to load the real model

    def __init__(self, reply):
        self.reply = reply

    def stream_chat(self, messages, stats=None, **kw):
        stats = stats or GenStats()
        stats.prompt_tokens, stats.prompt_eval_ms = 100, 50.0
        for w in self.reply.split(" "):
            stats.completion_tokens += 1
            yield w + " "
        stats.generate_ms, stats.total_ms = 100.0, 150.0


@pytest.fixture
def index(tmp_path):
    idx = Index(tmp_path / "i.db", FakeEmbedder())
    idx.rebuild(sorted((ROOT / "localpilot/corpus/manuals").glob("*.md")), ROOT)
    return idx


def test_manual_pages_become_chunks():
    chunks = chunk_file(ROOT / "localpilot/corpus/manuals/cv200-conveyor.md", ROOT)
    assert [c.page for c in chunks] == list(range(1, 9))
    assert chunks[1].title.startswith("CV-200") and "VG 220" in chunks[1].text


def test_corpus_includes_project_docs_with_unique_names():
    names = [chunk_file(p, ROOT)[0].doc for p in corpus_files(ROOT)]
    assert len(names) == len(set(names))


def test_retrieval_finds_the_gold_page(index):
    hits = index.search("What does fault F12 on the conveyor mean", 4)
    assert any(c.doc == "cv200-conveyor" and c.page == 7 for c, _ in hits)


def test_low_retrieval_score_abstains_without_calling_the_model(index):
    class Exploding(FakeModel):
        def stream_chat(self, *a, **k):
            raise AssertionError("the model must not be asked")
    a = Assistant(index, Exploding(""), min_score=0.99).answer("What is the warranty?")
    assert a.text == NOT_FOUND and a.abstained and "below" in a.reason


def test_citations_are_parsed_and_bounded(index):
    a = Assistant(index, FakeModel("Use ISO VG 220 oil, 1.8 litres [1]. Also see [9]."), min_score=0.0).answer("gearbox oil?")
    assert a.cited == [1] and not a.abstained


def test_model_saying_not_found_is_an_abstention(index):
    a = Assistant(index, FakeModel(NOT_FOUND), min_score=0.0).answer("price of a belt?")
    assert a.abstained


def test_actions_need_confirmation_and_expire(tmp_path, monkeypatch):
    store = ActionStore(tmp_path / "a.db")
    order = WorkOrder(asset="CV-200 conveyor", problem="Belt slips", action="Check tension", priority="high", parts=[])
    pid = store.propose(order)
    assert store.list() == []  # nothing happens before confirmation
    done = store.confirm(pid)
    assert done["id"].startswith("WO-") and store.list()[0]["asset"] == "CV-200 conveyor"
    with pytest.raises(KeyError):
        store.confirm(pid)  # cannot run twice
    pid2 = store.propose(order)
    later = time.time() + actions_mod.PENDING_TTL_S + 1
    monkeypatch.setattr(actions_mod.time, "time", lambda: later)
    with pytest.raises(TimeoutError):
        store.confirm(pid2)


def test_api_chat_stream_and_health(tmp_path, monkeypatch):
    monkeypatch.setenv("LP_DATA", str(tmp_path))
    import importlib

    import localpilot.app as appmod
    importlib.reload(appmod)
    from fastapi.testclient import TestClient

    app = appmod.create_app(model=FakeModel("Grease every 250 hours [1]."), embedder=FakeEmbedder(), min_score=0.0)  # the fake embedder scores lower than bge-small
    with TestClient(app) as c:
        assert c.get("/api/health").json()["internet_required"] is False
        with c.stream("POST", "/api/chat", json={"question": "How often do I grease the pulley bearings?"}) as r:
            body = "".join(r.iter_text())
        assert "event: sources" in body and "event: done" in body
        done = json.loads(body.split("event: done")[1].split("data: ")[1].split("\r\n")[0].split("\n")[0])
        assert done["metrics"]["ttft_ms"] == 50.0 and done["cited"] == [1]
        assert c.post("/api/actions/nope/confirm").status_code == 404


def test_citation_grammar_compiles_and_names_the_sources():
    from llama_cpp import LlamaGrammar

    from localpilot.assistant import citation_grammar
    g = citation_grammar(4)
    assert '"I could not find that in the local documents."' in g and "[1234]" in g
    LlamaGrammar.from_string(g, verbose=False)  # raises on a syntax error
