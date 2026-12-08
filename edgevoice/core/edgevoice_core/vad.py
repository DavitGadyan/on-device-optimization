"""Silero VAD v5 (ONNX) and an utterance segmenter on top of it."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

FRAME = 512  # samples at 16 kHz = 32 ms
CONTEXT = 64  # v5 prepends the previous 64 samples to each frame


class SileroVad:
    def __init__(self, path: str, threads: int = 1) -> None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self) -> None:
        self.state = np.zeros((2, 1, 128), dtype=np.float32)
        self.context = np.zeros((1, CONTEXT), dtype=np.float32)

    def prob(self, frame: np.ndarray) -> float:
        x = np.concatenate([self.context, frame.reshape(1, FRAME).astype(np.float32)], axis=1)
        out, self.state = self.session.run(None, {"input": x, "state": self.state, "sr": np.array(16000, dtype=np.int64)})
        self.context = x[:, -CONTEXT:]
        return float(out[0, 0])


@dataclass
class SegmenterConfig:
    threshold: float = 0.5
    neg_threshold: float = 0.35
    min_silence_ms: int = 320  # end-of-utterance hangover: the final transcript cannot come sooner than this
    min_speech_ms: int = 200
    pad_ms: int = 96


class Segmenter:
    """Feeds 512-sample frames; yields ("start", sample) and ("end", sample) as speech begins and ends."""

    def __init__(self, vad: SileroVad | None, cfg: SegmenterConfig | None = None) -> None:
        self.vad, self.cfg = vad, cfg or SegmenterConfig()
        self.reset()

    def reset(self) -> None:
        self.pos = 0
        self.in_speech = False
        self.start = 0
        self.silence = 0
        if self.vad:
            self.vad.reset()

    def push(self, frame: np.ndarray) -> list[tuple[str, int]]:
        events: list[tuple[str, int]] = []
        # VAD disabled: everything is speech (the "VAD off" experiment); the caller ends utterances itself.
        p = self.vad.prob(frame) if self.vad else 1.0
        sr = 16
        if not self.in_speech and p >= self.cfg.threshold:
            self.in_speech, self.start, self.silence = True, max(0, self.pos - self.cfg.pad_ms * sr), 0
            events.append(("start", self.start))
        elif self.in_speech:
            self.silence = self.silence + FRAME if p < self.cfg.neg_threshold else 0
            if self.silence >= self.cfg.min_silence_ms * sr:
                end = self.pos + FRAME - self.silence + self.cfg.pad_ms * sr
                if end - self.start >= self.cfg.min_speech_ms * sr:
                    events.append(("end", end))
                self.in_speech = False
        self.pos += FRAME
        return events
