"""One camera: ingest -> detect -> track -> rules -> events, with per-stage timing and a live snapshot for the API."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from edge_shared.adapter import create_adapter
from edge_shared.device_metrics import read_device_metrics

from .config import Camera, SiteConfig
from .geometry import point_in_polygon  # noqa: F401  (re-exported for tests)
from .ingest import Source
from .rules import RuleEngine
from .store import EventStore
from .tracker import IouTracker

log = logging.getLogger("sentinel.pipeline")
STAGES = ("ingest", "detect", "track", "rules", "event")
LIVE_WIDTH = 960


def _annotate(image: np.ndarray, camera: Camera, tracks, highlight: int | None) -> np.ndarray:
    out = image.copy()
    h, w = out.shape[:2]
    for z in camera.zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        cv2.polylines(out, [pts], True, (0, 214, 255) if z.kind == "restricted" else (255, 255, 255), max(2, w // 400))
    for t in tracks:
        x1, y1, x2, y2 = map(int, t.box)
        col = (85, 170, 31) if t.track_id == highlight else (255, 255, 255)
        cv2.rectangle(out, (x1, y1), (x2, y2), col, max(2, w // 320))
        cv2.putText(out, f"{t.class_name} #{t.track_id}", (x1, max(18, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, w / 1400, col, 2)
    return out


class CameraPipeline(threading.Thread):
    def __init__(self, camera: Camera, cfg: SiteConfig, store: EventStore, live_dir: Path, repo: Path) -> None:
        super().__init__(daemon=True, name=f"cam-{camera.id}")
        self.camera, self.cfg, self.store = camera, cfg, store
        self.live_dir = live_dir
        self.adapter = create_adapter(repo / cfg.model)
        self.adapter.load_model(repo / cfg.model, {"threads": cfg.threads})
        self.adapter.warmup(5)
        meta = self.adapter.meta
        self.model_version = meta.model_version
        self.engine = RuleEngine(camera, cfg.rules, set(meta.class_names))
        self.tracker = IouTracker()
        self.source = Source(camera.source, camera.loop)
        self.timings: dict[str, deque] = {s: deque(maxlen=300) for s in (*STAGES, "frame", "event_latency")}
        self.processed = 0
        self.started = time.time()
        self.stop_flag = threading.Event()
        self.lock = threading.Lock()

    def reconfigure(self, cfg: SiteConfig) -> None:
        cam = next((c for c in cfg.cameras if c.id == self.camera.id), None)
        if cam is not None:
            with self.lock:
                self.cfg, self.camera = cfg, cam
                self.engine.configure(cam, cfg.rules)

    def run(self) -> None:
        """Never lets one bad frame end the camera: errors are logged, shown in the status, and the loop continues."""
        failures = 0
        while not self.stop_flag.is_set():
            try:
                self._step()
                failures = 0
            except Exception as exc:  # noqa: BLE001 - recovery is the point here
                failures += 1
                log.exception("camera %s: frame failed (%d in a row)", self.camera.id, failures)
                self.source.status = f"recovering after error: {type(exc).__name__}"
                self._publish_status()
                time.sleep(min(10.0, 0.5 * failures))

    def _step(self) -> None:
        period = 1.0 / self.camera.max_fps
        t0 = time.perf_counter()
        frame = self.source.read()
        if frame is None:
            self._publish_status()
            return
        t_ingest = time.perf_counter()
        with self.lock:
            cfg, cam = self.cfg, self.camera
        result = self.adapter.detect(frame.image, conf=cfg.rules.confidence)
        dets = [d for d in result.detections if d.class_name in cfg.track_classes]
        t_detect = time.perf_counter()
        h, w = frame.image.shape[:2]
        tracks = self.tracker.update(dets, frame.captured_at, w, h)
        t_track = time.perf_counter()
        events = self.engine.evaluate(tracks, frame.captured_at)
        t_rules = time.perf_counter()
        for ev in events:
            latency = (time.time() - frame.captured_at) * 1000
            snap = _annotate(frame.image, cam, tracks, ev.track_id)
            self.store.add(ts=frame.captured_at, camera_id=cam.id, type=ev.type, zone_id=ev.zone_id, track_id=ev.track_id,
                           class_name=ev.class_name, confidence=ev.confidence, model_version=self.model_version,
                           latency_ms=latency, details=ev.details, frame=snap)
            self.timings["event_latency"].append(latency)
            log.info("event %s camera=%s zone=%s track=%s", ev.type, cam.id, ev.zone_id, ev.track_id)
        t_event = time.perf_counter()
        for name, a, b in (("ingest", t0, t_ingest), ("detect", t_ingest, t_detect), ("track", t_detect, t_track),
                           ("rules", t_track, t_rules), ("event", t_rules, t_event), ("frame", t0, t_event)):
            self.timings[name].append((b - a) * 1000)
        self.processed += 1
        self._publish(frame, tracks, result)
        spare = period - (time.perf_counter() - t0)
        if spare > 0:
            time.sleep(spare)

    def stats(self) -> dict:
        def med(q):
            return float(np.median(q)) if q else None
        return {k: med(v) for k, v in self.timings.items()}

    def _write(self, name: str, data: bytes) -> None:
        tmp = self.live_dir / f".{name}.tmp"
        tmp.write_bytes(data)
        tmp.replace(self.live_dir / name)

    def _publish_status(self) -> None:
        self._write(f"{self.camera.id}.json", json.dumps({"camera_id": self.camera.id, "status": self.source.status,
                                                          "heartbeat": time.time()}).encode())

    def _publish(self, frame, tracks, result) -> None:
        h, w = frame.image.shape[:2]
        scale = LIVE_WIDTH / w
        small = cv2.resize(frame.image, (LIVE_WIDTH, int(h * scale)), interpolation=cv2.INTER_AREA)
        ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 78])
        if ok:
            self._write(f"{self.camera.id}.jpg", jpg.tobytes())
        last = {k: (v[-1] if v else None) for k, v in self.timings.items()}
        elapsed = time.time() - self.started
        payload = {
            "camera_id": self.camera.id,
            "status": self.source.status,
            "heartbeat": time.time(),
            "frame_index": frame.index,
            "captured_at": frame.captured_at,
            "source_size": [w, h],
            "image_size": [small.shape[1], small.shape[0]],
            "detections": [{"x1": t.box[0], "y1": t.box[1], "x2": t.box[2], "y2": t.box[3], "class_name": t.class_name,
                            "confidence": round(t.confidence, 3), "track_id": t.track_id} for t in tracks],
            "occupancy": dict(self.engine.occupancy),
            "last_frame_ms": {s: last[s] for s in STAGES},
            "median_ms": self.stats(),
            "processed": self.processed,
            "fps": round(self.processed / elapsed, 2) if elapsed > 0 else None,
            "ppe": self.engine.ppe_status(),
            "model_version": self.model_version,
            "runtime": json.loads(self.adapter.get_runtime_info().model_dump_json()),
            "device": json.loads(read_device_metrics().model_dump_json()),
        }
        self._write(f"{self.camera.id}.json", json.dumps(payload).encode())
