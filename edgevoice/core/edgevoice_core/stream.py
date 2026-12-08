"""Chunked streaming: audio arrives in chunks, VAD finds utterances, partial transcripts while speaking, a final one at the end."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .asr import AsrResult, WhisperOnnx
from .vad import FRAME, Segmenter

SR = 16000


@dataclass
class StreamEvent:
    kind: str  # "speech_start", "partial", "final"
    text: str = ""
    result: AsrResult | None = None
    audio_start_s: float = 0.0
    audio_end_s: float = 0.0
    compute_ms: float = 0.0
    extra: dict = field(default_factory=dict)


class StreamingTranscriber:
    def __init__(self, asr: WhisperOnnx, segmenter: Segmenter, partial_every_s: float = 1.0, max_utterance_s: float = 15.0) -> None:
        self.asr, self.seg = asr, segmenter
        self.partial_every = int(partial_every_s * SR)
        self.max_utt = int(max_utterance_s * SR)
        self.reset()

    def reset(self) -> None:
        self.seg.reset()
        self.buf = np.zeros(0, dtype=np.float32)  # everything since the stream began (trimmed as utterances close)
        self.offset = 0  # absolute sample index of buf[0]
        self.pending = np.zeros(0, dtype=np.float32)
        self.utt_start: int | None = None
        self.last_partial = 0

    def push(self, pcm: np.ndarray) -> list[StreamEvent]:
        """Feed any chunk size; returns events produced by it."""
        events: list[StreamEvent] = []
        self.buf = np.concatenate([self.buf, pcm.astype(np.float32)])
        self.pending = np.concatenate([self.pending, pcm.astype(np.float32)])
        while self.pending.shape[0] >= FRAME:
            frame, self.pending = self.pending[:FRAME], self.pending[FRAME:]
            for kind, at in self.seg.push(frame):
                if kind == "start":
                    self.utt_start, self.last_partial = at, at
                    events.append(StreamEvent("speech_start", audio_start_s=at / SR))
                elif kind == "end" and self.utt_start is not None:
                    events.append(self._final(self.utt_start, at))
            pos = self.seg.pos
            if self.utt_start is not None and self.seg.in_speech:
                if pos - self.utt_start >= self.max_utt:  # very long speech: close it so latency stays bounded
                    events.append(self._final(self.utt_start, pos))
                    self.utt_start, self.seg.start = pos, pos
                elif pos - self.last_partial >= self.partial_every:
                    self.last_partial = pos
                    events.append(self._run("partial", self.utt_start, pos))
        return events

    def flush(self) -> list[StreamEvent]:
        if self.utt_start is not None and self.seg.in_speech:
            ev = self._final(self.utt_start, self.seg.pos)
            self.seg.in_speech = False
            return [ev]
        return []

    def _slice(self, a: int, b: int) -> np.ndarray:
        return self.buf[max(0, a - self.offset): max(0, b - self.offset)]

    def _run(self, kind: str, a: int, b: int) -> StreamEvent:
        t0 = time.perf_counter()
        r = self.asr.transcribe(self._slice(a, b))
        return StreamEvent(kind, r.text, r, a / SR, b / SR, (time.perf_counter() - t0) * 1e3)

    def _final(self, a: int, b: int) -> StreamEvent:
        ev = self._run("final", a, b)
        cut = b - self.offset
        if cut > 0:  # forget audio before this utterance's end
            self.buf, self.offset = self.buf[cut:], b
        self.utt_start = None
        return ev
