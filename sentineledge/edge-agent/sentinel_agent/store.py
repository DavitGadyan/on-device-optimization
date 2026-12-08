"""Local event store: SQLite rows plus JPEG snapshots, with a retention policy. No network needed."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

import cv2
import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts REAL NOT NULL,
  camera_id TEXT NOT NULL,
  type TEXT NOT NULL,
  zone_id TEXT,
  track_id INTEGER,
  class_name TEXT,
  confidence REAL,
  model_version TEXT NOT NULL,
  snapshot TEXT,
  latency_ms REAL,
  details TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS events_ts ON events(ts);
CREATE INDEX IF NOT EXISTS events_camera ON events(camera_id, ts);
"""


class EventStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.snapshots = self.root / "snapshots"
        self.snapshots.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "events.db", check_same_thread=False, timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")  # the API reads while the agent writes
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()  # one connection shared by every camera thread: writes are serialised

    def add(self, *, ts: float, camera_id: str, type: str, zone_id: str | None, track_id: int | None,
            class_name: str | None, confidence: float | None, model_version: str, latency_ms: float | None,
            details: dict, frame: np.ndarray | None) -> int:
        snap = None
        if frame is not None:
            name = f"{camera_id}_{int(ts * 1000)}_{type}.jpg"
            cv2.imwrite(str(self.snapshots / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
            snap = name
        with self.lock:
            return self._insert(ts, camera_id, type, zone_id, track_id, class_name, confidence, model_version, snap,
                                latency_ms, details)

    def _insert(self, ts, camera_id, type, zone_id, track_id, class_name, confidence, model_version, snap, latency_ms,
                details) -> int:
        cur = self.db.execute(
            "INSERT INTO events (ts, camera_id, type, zone_id, track_id, class_name, confidence, model_version,"
            " snapshot, latency_ms, details) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (ts, camera_id, type, zone_id, track_id, class_name, confidence, model_version, snap, latency_ms,
             json.dumps(details)),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def purge(self, retention_days: float, now: float | None = None) -> int:
        cutoff = (now or time.time()) - retention_days * 86400
        with self.lock:
            return self._purge(cutoff)

    def _purge(self, cutoff: float) -> int:
        rows = self.db.execute("SELECT snapshot FROM events WHERE ts < ?", (cutoff,)).fetchall()
        for (snap,) in rows:
            if snap:
                (self.snapshots / snap).unlink(missing_ok=True)
        n = self.db.execute("DELETE FROM events WHERE ts < ?", (cutoff,)).rowcount
        self.db.commit()
        return n
