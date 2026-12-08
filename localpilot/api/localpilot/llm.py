"""llama.cpp through llama-cpp-python: one model, one generation at a time, with timings for every call."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GenStats:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    prompt_eval_ms: float = 0.0  # time to first token: prompt processing plus the first sampled token
    generate_ms: float = 0.0  # after the first token
    total_ms: float = 0.0
    peak_rss_mb: float | None = None

    @property
    def prompt_tps(self) -> float | None:
        return self.prompt_tokens / (self.prompt_eval_ms / 1000) if self.prompt_eval_ms else None

    @property
    def gen_tps(self) -> float | None:
        return (self.completion_tokens - 1) / (self.generate_ms / 1000) if self.generate_ms and self.completion_tokens > 1 else None


def chatml(messages: list[dict]) -> str:
    """Qwen2.5's chat template, written out so the prompt (and its token count) is exactly what the model sees."""
    out = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
    return out + "<|im_start|>assistant\n"


@dataclass
class Model:
    path: Path
    n_ctx: int = 4096
    threads: int = 4
    _llm: object = field(default=None, repr=False)
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def load(self) -> None:
        from llama_cpp import Llama

        t0 = time.perf_counter()
        self._llm = Llama(model_path=str(self.path), n_ctx=self.n_ctx, n_threads=self.threads, n_batch=256, verbose=False,
                          use_mmap=True)
        self.load_ms = (time.perf_counter() - t0) * 1000

    @property
    def llm(self):
        if self._llm is None:
            self.load()
        return self._llm

    def count(self, text: str) -> int:
        return len(self.llm.tokenize(text.encode(), add_bos=False))

    def stream_chat(self, messages: list[dict], max_tokens: int = 384, temperature: float = 0.1, grammar=None,
                    stats: GenStats | None = None) -> Iterator[str]:
        """Yields text pieces; fills `stats` as it goes. Serialised: llama.cpp contexts are not shared between threads."""
        import psutil

        stats = stats if stats is not None else GenStats()
        with self.lock:
            t0 = time.perf_counter()
            first = None
            prompt = chatml(messages)
            stats.prompt_tokens = len(self.llm.tokenize(prompt.encode(), add_bos=False, special=True))
            it = self.llm.create_completion(prompt=prompt, max_tokens=max_tokens, temperature=temperature, stream=True,
                                            grammar=grammar, stop=["<|im_end|>", "<|endoftext|>"])
            for chunk in it:
                piece = chunk["choices"][0].get("text")
                if not piece:
                    continue
                if first is None:
                    first = time.perf_counter()
                    stats.prompt_eval_ms = (first - t0) * 1000
                stats.completion_tokens += 1
                yield piece
            end = time.perf_counter()
            stats.total_ms = (end - t0) * 1000
            stats.generate_ms = (end - first) * 1000 if first else 0.0
            stats.peak_rss_mb = psutil.Process().memory_info().rss / 2**20
