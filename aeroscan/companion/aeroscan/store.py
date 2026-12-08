"""On-board event store with store-and-forward: everything is written locally first; an outbox syncs when a link exists.

Retention: crops older than `retention_days` are deleted, and rows keep no image of a person (crops are blurred first).
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, mission TEXT, ts REAL, frame_ts REAL, class_name TEXT, confidence REAL,
  north REAL, east REAL, lat REAL, lon REAL, alt_m REAL, roll_deg REAL, pitch_deg REAL, yaw_deg REAL,
  crop TEXT, blurred INTEGER, model_version TEXT, latency_ms REAL, synced INTEGER DEFAULT 0, details TEXT DEFAULT '{}');
CREATE INDEX IF NOT EXISTS events_synced ON events(synced);
CREATE TABLE IF NOT EXISTS telemetry (ts REAL, north REAL, east REAL, alt_m REAL, yaw_deg REAL, mode TEXT, battery REAL, mission TEXT);
"""


def blur_people(crop: np.ndarray) -> np.ndarray:
    """Strong pixelation: enough that a face or clothing detail cannot be recovered from a stored crop."""
    h, w = crop.shape[:2]
    small = cv2.resize(crop, (max(1, w // 12), max(1, h // 12)), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


class EventStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        (self.root / "crops").mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "events.db", check_same_thread=False, timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def add(self, ev: dict, crop: np.ndarray | None, blur: bool) -> int:
        name = None
        if crop is not None and crop.size:
            if blur:
                crop = blur_people(crop)
            name = f"{ev['mission']}_{int(ev['frame_ts'] * 1000)}_{ev['class_name'].replace(' ', '-')}.jpg"
            cv2.imwrite(str(self.root / "crops" / name), crop, [cv2.IMWRITE_JPEG_QUALITY, 85])
        cols = ["mission", "ts", "frame_ts", "class_name", "confidence", "north", "east", "lat", "lon", "alt_m", "roll_deg",
                "pitch_deg", "yaw_deg", "model_version", "latency_ms"]
        with self.lock:
            cur = self.db.execute(f"INSERT INTO events ({', '.join(cols)}, crop, blurred, details) VALUES ({', '.join('?' * (len(cols) + 3))})",
                                  [ev.get(c) for c in cols] + [name, int(blur), json.dumps(ev.get("details", {}))])
            self.db.commit()
            return int(cur.lastrowid)

    def telemetry(self, row: tuple) -> None:
        with self.lock:
            self.db.execute("INSERT INTO telemetry VALUES (?,?,?,?,?,?,?,?)", row)

    def commit(self) -> None:
        with self.lock:
            self.db.commit()

    def sync(self, send: Callable[[list[dict]], bool], batch: int = 50) -> int:
        """Send unsynced events in order; mark them only after the receiver confirms. Returns how many were sent."""
        sent = 0
        while True:
            with self.lock:
                rows = self.db.execute("SELECT * FROM events WHERE synced = 0 ORDER BY id LIMIT ?", (batch,)).fetchall()
                cols = [d[0] for d in self.db.execute("SELECT * FROM events LIMIT 0").description]
            if not rows:
                return sent
            payload = [dict(zip(cols, r)) for r in rows]
            if not send(payload):
                return sent  # link down: keep them for next time, nothing is lost
            with self.lock:
                self.db.executemany("UPDATE events SET synced = 1 WHERE id = ?", [(p["id"],) for p in payload])
                self.db.commit()
            sent += len(payload)

    def purge(self, retention_days: float, now: float | None = None) -> int:
        cutoff = (now or time.time()) - retention_days * 86400
        with self.lock:
            rows = self.db.execute("SELECT crop FROM events WHERE ts < ? AND synced = 1", (cutoff,)).fetchall()
            for (c,) in rows:
                if c:
                    (self.root / "crops" / c).unlink(missing_ok=True)
            n = self.db.execute("DELETE FROM events WHERE ts < ? AND synced = 1", (cutoff,)).rowcount  # never drop unsent data
            self.db.commit()
            return n
