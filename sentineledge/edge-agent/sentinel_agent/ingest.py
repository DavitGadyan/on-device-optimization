"""Camera ingest with reconnect. Files replay in real time (frames are skipped, not queued), like a live feed."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

import cv2
import numpy as np

log = logging.getLogger("sentinel.ingest")


@dataclass
class Frame:
    image: np.ndarray
    captured_at: float  # wall clock when the frame was taken from the source
    index: int


class Source:
    def __init__(self, uri: str, loop: bool = False) -> None:
        self.uri = uri
        self.loop = loop
        self.cap: cv2.VideoCapture | None = None
        self.status = "connecting"
        self.attempts = 0
        self.is_file = not (uri.startswith(("rtsp://", "http://", "https://", "usb:")))
        self._t0 = 0.0
        self._fps = 25.0
        self._pos = 0

    def _open(self) -> bool:
        target = int(self.uri[4:]) if self.uri.startswith("usb:") else self.uri
        self.cap = cv2.VideoCapture(target)
        if not self.cap.isOpened():
            return False
        self._fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        self._t0 = time.monotonic()
        self._pos = 0
        return True

    def read(self) -> Frame | None:
        """Next frame, or None while (re)connecting. Never raises: the pipeline keeps its loop."""
        if self.cap is None or not self.cap.isOpened():
            if not self._open():
                self.attempts += 1
                self.status = f"reconnecting (attempt {self.attempts})"
                time.sleep(min(30.0, 0.5 * 2 ** min(self.attempts, 6)))
                return None
            self.attempts = 0
        if self.is_file:
            # Real-time replay: skip to the frame that wall-clock time says is current.
            due = int((time.monotonic() - self._t0) * self._fps)
            while self._pos < due - 1:
                if not self.cap.grab():
                    break
                self._pos += 1
        ok, image = self.cap.read()
        if not ok:
            if self.is_file and self.loop:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                self._t0 = time.monotonic()
                self._pos = 0
                return None
            log.warning("source %s lost; reconnecting", self.uri)
            self.cap.release()
            self.cap = None
            self.status = "reconnecting"
            return None
        self._pos += 1
        self.status = "live"
        return Frame(image, time.time(), self._pos)

    def close(self) -> None:
        if self.cap is not None:
            self.cap.release()
