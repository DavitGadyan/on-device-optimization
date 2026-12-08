"""Whisper tiny.en on ONNX Runtime: encoder once, greedy decoder loop without a KV cache.

No KV cache keeps one static decoder graph: simple to port to Kotlin and to compile for an NPU. Commands are a
few tokens, so recomputing the prefix costs little; long dictation pays more (measured, see the benchmarks).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .features import N_SAMPLES, SAMPLE_RATE, log_mel


@dataclass
class AsrResult:
    text: str
    tokens: list[int]
    avg_logprob: float  # mean log-probability of the chosen tokens: the confidence the UI shows
    audio_s: float
    timings_ms: dict[str, float] = field(default_factory=dict)

    @property
    def rtf(self) -> float:
        return (sum(self.timings_ms.values()) / 1000) / self.audio_s if self.audio_s else 0.0


class WhisperOnnx:
    def __init__(self, encoder: str | Path, decoder: str | Path, tokenizer: str | Path, filters: str | Path,
                 threads: int | None = None, providers: list[str] | None = None) -> None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        if threads:
            opts.intra_op_num_threads = threads
        prov = providers or ["CPUExecutionProvider"]
        self.encoder = ort.InferenceSession(str(encoder), sess_options=opts, providers=prov)
        self.decoder = ort.InferenceSession(str(decoder), sess_options=opts, providers=prov)
        tok = json.loads(Path(tokenizer).read_text())
        self.bytes = [bytes.fromhex(h) for h in tok["bytes_hex"]]
        sp = tok["special"]
        self.sot, self.eot, self.no_ts = sp["sot"], sp["eot"], sp["no_timestamps"]
        self.first_ts = sp["first_timestamp"]
        self.suppress = np.array(sp["suppress"], dtype=np.int64)
        self.begin_suppress = np.array(sp["begin_suppress"], dtype=np.int64)
        self.filters = np.load(filters) if str(filters).endswith(".npy") else np.asarray(json.loads(Path(filters).read_text())["data"],
                                                                                          dtype=np.float32).reshape(80, 201)
        self.enc_in = self.encoder.get_inputs()[0].name
        names = [i.name for i in self.decoder.get_inputs()]
        self.dec_ids = next(n for n in names if "input_ids" in n)
        self.dec_hidden = next(n for n in names if "encoder" in n)
        self.providers = self.encoder.get_providers()

    def decode_tokens(self, tokens: list[int]) -> str:
        raw = b"".join(self.bytes[t] for t in tokens if t < self.eot and t < len(self.bytes))
        return raw.decode("utf-8", errors="replace").strip()

    def transcribe(self, audio: np.ndarray, max_tokens: int = 96) -> AsrResult:
        audio = np.asarray(audio, dtype=np.float32)[:N_SAMPLES]
        t0 = time.perf_counter()
        mel = log_mel(audio, self.filters)[None]
        t1 = time.perf_counter()
        hidden = self.encoder.run(None, {self.enc_in: mel})[0]
        t2 = time.perf_counter()
        tokens = [self.sot, self.no_ts]
        out: list[int] = []
        logps: list[float] = []
        for step in range(max_tokens):
            logits = self.decoder.run(None, {self.dec_ids: np.array([tokens], dtype=np.int64), self.dec_hidden: hidden})[0][0, -1]
            logits = logits.astype(np.float64)
            logits[self.suppress] = -np.inf
            logits[self.first_ts:] = -np.inf  # no timestamps
            if step == 0:
                logits[self.begin_suppress] = -np.inf
            nxt = int(np.argmax(logits))
            m = logits[np.isfinite(logits)].max()
            lse = m + np.log(np.exp(logits[np.isfinite(logits)] - m).sum())
            logps.append(float(logits[nxt] - lse))
            if nxt == self.eot:
                break
            tokens.append(nxt)
            out.append(nxt)
        t3 = time.perf_counter()
        return AsrResult(
            text=self.decode_tokens(out), tokens=out, avg_logprob=float(np.mean(logps)) if logps else 0.0,
            audio_s=len(audio) / SAMPLE_RATE,
            timings_ms={"features": (t1 - t0) * 1e3, "encoder": (t2 - t1) * 1e3, "decoder": (t3 - t2) * 1e3},
        )
