"""Deterministic command layer. The ASR text is matched against a small grammar; nothing here is a language model.

Rules (spec 4.4.4): an action runs only when the match confidence passes the threshold, and actions marked
`confirm` also need a spoken "yes" / "confirm" within the confirmation window. Everything else is a no-op with
a reason the UI can show.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from difflib import SequenceMatcher

NUMBER_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                "eight": "8", "nine": "9", "ten": "10"}
FILLERS = {"please", "now", "the", "a", "an", "uh", "um", "okay", "ok", "hey", "can", "you", "could", "would", "just"}


@dataclass(frozen=True)
class Intent:
    name: str
    label: str
    phrases: tuple[str, ...]
    confirm: bool = False  # needs an explicit "yes" before it runs


INTENTS: tuple[Intent, ...] = (
    Intent("start_recording", "Start recording", ("start recording", "begin recording", "record", "start the recording")),
    Intent("stop_recording", "Stop recording", ("stop recording", "end recording", "finish recording")),
    Intent("show_last_inspection", "Show the last inspection", ("show last inspection", "show me last inspection",
                                                                "open last inspection", "last inspection")),
    Intent("count_boxes", "Count the boxes", ("count boxes", "count the boxes", "how many boxes")),
    Intent("translate_sentence", "Translate this sentence", ("translate this sentence", "translate this", "translate")),
    Intent("stop_process", "Stop the process", ("stop process", "stop the process", "halt process", "emergency stop process"),
           confirm=True),
)
CONFIRM_WORDS = {"yes", "confirm", "confirmed", "do it", "affirmative"}
CANCEL_WORDS = {"no", "cancel", "abort", "never mind", "nevermind"}


def normalise(text: str) -> str:
    words = re.sub(r"[^a-z0-9' ]+", " ", text.lower()).split()
    words = [NUMBER_WORDS.get(w, w) for w in words]
    return " ".join(w for w in words if w not in FILLERS)


def score(text: str, phrase: str) -> float:
    """Similarity of the utterance to one grammar phrase, 0..1. Exact containment of the phrase scores 1."""
    t, p = normalise(text), normalise(phrase)
    if not t or not p:
        return 0.0
    if re.search(rf"\b{re.escape(p)}\b", t):
        return 1.0
    whole = SequenceMatcher(None, t, p).ratio()
    # Best window of the utterance with the phrase's word count: tolerates extra words around the command.
    tw, n = t.split(), len(p.split())
    windows = [" ".join(tw[i:i + n]) for i in range(max(1, len(tw) - n + 1))]
    best = max(SequenceMatcher(None, w, p).ratio() for w in windows)
    return round(max(whole, best * 0.97), 3)


@dataclass
class Match:
    intent: Intent | None
    confidence: float
    runner_up: float


def match(text: str) -> Match:
    scored = sorted(((max(score(text, p) for p in i.phrases), i) for i in INTENTS), key=lambda x: -x[0])
    (best, intent), (second, _) = scored[0], scored[1]
    return Match(intent if best > 0 else None, best, second)


@dataclass
class Decision:
    kind: str  # "run", "confirm", "clarify", "ignored", "cancelled", "nothing_pending"
    intent: Intent | None
    confidence: float
    message: str


@dataclass
class CommandSession:
    """Turns transcripts into decisions. Thresholds are explicit so the diagnostics screen can show them."""

    accept: float = 0.82
    clarify: float = 0.72  # distractor speech scored up to 0.675 on the test clips; real near-misses score 0.9+
    margin: float = 0.08  # the best intent must beat the runner-up by this much
    confirm_window_s: float = 10.0
    pending: tuple[Intent, float] | None = None
    log: list[Decision] = field(default_factory=list)

    def handle(self, text: str, now: float | None = None, spoken_at: float | None = None) -> Decision:
        """`now` opens a confirmation window; `spoken_at` (when the utterance began) is checked against it."""
        now = time.monotonic() if now is None else now
        d = self._decide(text, now, now if spoken_at is None else spoken_at)
        self.log.append(d)
        return d

    def _decide(self, text: str, now: float, spoken_at: float) -> Decision:
        norm = normalise(text)
        if self.pending:
            intent, since = self.pending
            if spoken_at - since > self.confirm_window_s:
                self.pending = None
            elif norm in CONFIRM_WORDS or any(w in norm.split() for w in ("yes", "confirm")):
                self.pending = None
                return Decision("run", intent, 1.0, f"Confirmed: {intent.label}.")
            elif norm in CANCEL_WORDS or any(w in norm.split() for w in ("no", "cancel", "abort")):
                self.pending = None
                return Decision("cancelled", intent, 1.0, f"Cancelled: {intent.label}.")
        if norm in CONFIRM_WORDS:
            return Decision("nothing_pending", None, 0.0, "Nothing is waiting for confirmation.")
        m = match(text)
        if m.intent is None or m.confidence < self.clarify:
            return Decision("ignored", None, m.confidence, "No command recognised. No action taken.")
        if m.confidence < self.accept or m.confidence - m.runner_up < self.margin:
            return Decision("clarify", m.intent, m.confidence, f"Did you mean \"{m.intent.label}\"? Say the command again.")
        if m.intent.confirm:
            self.pending = (m.intent, now)
            return Decision("confirm", m.intent, m.confidence, f"{m.intent.label}: say \"yes\" to confirm or \"cancel\".")
        return Decision("run", m.intent, m.confidence, f"{m.intent.label}.")
