"""Local retrieval: page-level chunks, bge-small embeddings on ONNX Runtime, cosine search over a SQLite table."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge retrieval instruction


@dataclass
class Chunk:
    doc: str
    title: str
    page: int
    text: str
    source: str  # repo-relative path
    kind: str  # "manual" or "project doc"


def _front_matter(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        head, _, body = text[3:].partition("\n---")
        meta = dict(line.split(":", 1) for line in head.strip().splitlines() if ":" in line)
        return {k.strip(): v.strip() for k, v in meta.items()}, body
    return {}, text


def chunk_file(path: Path, root: Path) -> list[Chunk]:
    """Manuals split at their <!-- page N --> markers; other Markdown splits at level-2 headings, numbered as pages."""
    meta, body = _front_matter(path.read_text())
    # Unique names: a README is named after its folder, a deployment guide gets a suffix (it shares the product name).
    doc = f"{path.parent.name}-readme" if path.stem.lower() == "readme" else path.stem
    if path.parent.name == "deployment-guides":
        doc = f"{path.stem}-deployment-guide"
    rel = str(path.relative_to(root))
    title = meta.get("title") or (re.search(r"^# (.+)$", body, re.M) or [None, doc])[1]
    parts = re.split(r"<!--\s*page\s+(\d+)\s*-->", body)
    out: list[Chunk] = []
    if len(parts) > 1:
        for i in range(1, len(parts), 2):
            text = re.sub(r"\s+", " ", parts[i + 1]).strip()
            if text:
                out.append(Chunk(doc, title, int(parts[i]), text, rel, "manual"))
        return out
    sections = re.split(r"(?m)^## ", body)
    for n, sec in enumerate(sections, start=1):
        text = re.sub(r"\s+", " ", sec).strip()
        if len(text) > 40:
            out.append(Chunk(doc, title, n, text[:2400], rel, "project doc"))
    return out


class Embedder:
    def __init__(self, model_dir: Path, threads: int = 2) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(model_dir / "model.onnx"), sess_options=opts, providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.tok.enable_padding()
        self.inputs = {i.name for i in self.session.get_inputs()}

    def embed(self, texts: list[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), 16):
            enc = self.tok.encode_batch(texts[i:i + 16])
            feeds = {"input_ids": np.array([e.ids for e in enc], np.int64),
                     "attention_mask": np.array([e.attention_mask for e in enc], np.int64)}
            if "token_type_ids" in self.inputs:
                feeds["token_type_ids"] = np.zeros_like(feeds["input_ids"])
            cls = self.session.run(None, feeds)[0][:, 0]  # bge uses the [CLS] vector
            out.append(cls / np.linalg.norm(cls, axis=1, keepdims=True))
        return np.concatenate(out).astype(np.float32)


class Index:
    def __init__(self, db_path: Path, embedder: Embedder) -> None:
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS chunks (id INTEGER PRIMARY KEY, doc TEXT, title TEXT, page INTEGER,"
                        " text TEXT, source TEXT, kind TEXT, vec BLOB)")
        self.embedder = embedder
        self._load()

    def _load(self) -> None:
        rows = self.db.execute("SELECT doc, title, page, text, source, kind, vec FROM chunks ORDER BY id").fetchall()
        self.chunks = [Chunk(*r[:6]) for r in rows]
        self.matrix = np.stack([np.frombuffer(r[6], np.float32) for r in rows]) if rows else np.zeros((0, 384), np.float32)

    def rebuild(self, files: list[Path], root: Path) -> int:
        chunks = [c for f in files for c in chunk_file(f, root)]
        vecs = self.embedder.embed([f"{c.title}. {c.text}" for c in chunks])
        self.db.execute("DELETE FROM chunks")
        self.db.executemany("INSERT INTO chunks (doc, title, page, text, source, kind, vec) VALUES (?,?,?,?,?,?,?)",
                            [(c.doc, c.title, c.page, c.text, c.source, c.kind, v.tobytes()) for c, v in zip(chunks, vecs)])
        self.db.commit()
        self._load()
        return len(chunks)

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        if not self.chunks:
            return []
        q = self.embedder.embed([QUERY_PREFIX + query])[0]
        scores = self.matrix @ q
        top = np.argsort(-scores)[:k]
        return [(self.chunks[i], float(scores[i])) for i in top]


def corpus_files(root: Path) -> list[Path]:
    files = sorted((root / "localpilot/corpus/manuals").glob("*.md"))
    for pattern in ("docs/deployment-guides/*.md", "docs/model-cards/*.md", "sentineledge/README.md", "edgevoice/README.md"):
        files += sorted(root.glob(pattern))
    return files
