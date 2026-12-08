"""Answers from local documents with page citations, and says so when the documents do not hold the answer."""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field

from .llm import GenStats, Model
from .rag import Chunk, Index

NOT_FOUND = "I could not find that in the local documents."
SYSTEM = (
    "You are LocalPilot, an assistant for maintenance technicians. Answer ONLY from the numbered sources below. "
    "After each fact, cite its source like [1] or [2]. Keep answers short and practical. "
    f"If the sources do not contain the answer, reply exactly: {NOT_FOUND} "
    "Never invent part numbers, values or procedures."
)


def citation_grammar(k: int) -> str:
    """GBNF: either the exact not-found sentence, or statements that each end in a source number 1..k.
    A 1.5 B model ignores "cite your sources" in the prompt (3 of 36 answers cited in the first evaluation);
    the grammar makes a citation the only way to finish a statement."""
    digits = "".join(str(i) for i in range(1, max(1, min(k, 9)) + 1))
    nf = NOT_FOUND.replace('"', '\\"')
    return (
        f'root ::= "{nf}" | stmt (" " stmt)*\n'
        f'stmt ::= [^\\[\\]\\n] [^\\[\\]\\n]* " [" [{digits}] "]" "."?\n'
    )


@dataclass
class Answer:
    text: str = ""
    sources: list[dict] = field(default_factory=list)
    cited: list[int] = field(default_factory=list)
    abstained: bool = False
    reason: str = ""
    retrieve_ms: float = 0.0
    stats: GenStats = field(default_factory=GenStats)


class Assistant:
    def __init__(self, index: Index, model: Model, min_score: float = 0.55, k: int = 4, cite_grammar: bool = True) -> None:
        self.index, self.model, self.min_score, self.k = index, model, min_score, k
        self.cite_grammar = cite_grammar  # off only in tests that use a fake model

    def retrieve(self, question: str) -> tuple[list[tuple[Chunk, float]], float]:
        t0 = time.perf_counter()
        hits = self.index.search(question, self.k)
        return hits, (time.perf_counter() - t0) * 1000

    @staticmethod
    def source_dict(i: int, c: Chunk, score: float) -> dict:
        return {"n": i, "doc": c.doc, "title": c.title, "page": c.page, "source": c.source, "kind": c.kind,
                "score": round(score, 3), "text": c.text}

    def stream(self, question: str) -> Iterator[tuple[str, object]]:
        """Yields ("sources", list), ("token", str)..., then ("done", Answer)."""
        ans = Answer()
        hits, ans.retrieve_ms = self.retrieve(question)
        ans.sources = [self.source_dict(i + 1, c, s) for i, (c, s) in enumerate(hits)]
        yield "sources", ans.sources
        if not hits or hits[0][1] < self.min_score:
            # Retrieval found nothing close enough: answer without asking the model, so it cannot make something up.
            ans.text, ans.abstained = NOT_FOUND, True
            ans.reason = f"best source scored {hits[0][1]:.2f}, below {self.min_score}" if hits else "no documents indexed"
            yield "token", ans.text
            yield "done", ans
            return
        context = "\n\n".join(f"[{s['n']}] {s['title']}, page {s['page']}:\n{s['text']}" for s in ans.sources)
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Sources:\n{context}\n\nQuestion: {question}"}]
        for piece in self.model.stream_chat(messages, stats=ans.stats, grammar=self._grammar(len(ans.sources))):
            ans.text += piece
            yield "token", piece
        ans.text = ans.text.strip()
        ans.cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", ans.text) if 1 <= int(n) <= len(ans.sources)})
        if NOT_FOUND.lower().rstrip(".") in ans.text.lower():
            ans.abstained, ans.reason = True, "the model found no answer in the sources"
        elif not ans.cited:
            ans.reason = "answer has no citation; treat it as unverified"
        yield "done", ans

    def _grammar(self, k: int):
        if not self.cite_grammar:
            return None
        from llama_cpp import LlamaGrammar
        return LlamaGrammar.from_string(citation_grammar(k), verbose=False)

    def answer(self, question: str) -> Answer:
        out = None
        for kind, payload in self.stream(question):
            if kind == "done":
                out = payload
        return out  # type: ignore[return-value]
