"""SentinelEdge local API. Reads the agent's event store and live files; edits zones. No internet needed."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import time
from pathlib import Path

from edge_shared.benchmark.harness import load_records
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel
from sentinel_agent import config as cfgmod
from sentinel_agent.config import Tripwire, Zone

STALE_S = 10.0  # a busy CPU can delay a frame by seconds; a camera is "no signal" only after this
EVENT_TYPES = ("intrusion", "line_crossing", "dwell", "occupancy", "ppe_violation")


class CameraRules(BaseModel):
    zones: list[Zone]
    tripwires: list[Tripwire]


def create_app(data_dir: Path | None = None, config_path: Path | None = None, results_dir: Path | None = None) -> FastAPI:
    data = Path(data_dir or os.environ.get("SENTINEL_DATA", "sentineledge/data"))
    cfg_path = Path(config_path or os.environ.get("SENTINEL_CONFIG", "sentineledge/configs/demo.json"))
    results = Path(results_dir or os.environ.get("RESULTS_DIR", "docs/benchmark-results")) / "sentineledge"
    app = FastAPI(title="SentinelEdge local API", version="0.1.0")

    def db() -> sqlite3.Connection:
        path = data / "events.db"
        if not path.exists():
            raise HTTPException(503, "no event store yet: the edge agent has not started")
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        return con

    def live(cam_id: str) -> dict:
        path = data / "live" / f"{cam_id}.json"
        try:
            payload = json.loads(path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {"camera_id": cam_id, "status": "no signal", "stale": True}
        age = time.time() - payload.get("heartbeat", 0)
        payload["stale"] = age > STALE_S
        payload["age_s"] = round(age, 1)
        if payload["stale"]:
            payload["status"] = "agent not running" if age > 30 else "no signal"
        return payload

    def config() -> cfgmod.SiteConfig:
        return cfgmod.load(cfg_path)

    @app.get("/api/health")
    def health() -> dict:
        cfg = config()
        states = [live(c.id) for c in cfg.cameras]
        return {"status": "ok", "project": "sentineledge", "site": cfg.site, "cameras": len(states),
                "cameras_live": sum(not s["stale"] for s in states), "store": (data / "events.db").exists(),
                "internet_required": False}

    @app.get("/api/cameras")
    def cameras() -> list[dict]:
        out = []
        for c in config().cameras:
            s = live(c.id)
            out.append({**c.model_dump(mode="json"), "status": s["status"], "stale": s["stale"], "fps": s.get("fps"),
                        "occupancy": s.get("occupancy", {}), "ppe": s.get("ppe")})
        return out

    @app.get("/api/live/{cam_id}")
    def live_state(cam_id: str) -> dict:
        if cam_id not in {c.id for c in config().cameras}:
            raise HTTPException(404, f"unknown camera {cam_id!r}")
        return live(cam_id)

    @app.get("/api/frame/{cam_id}.jpg")
    def frame(cam_id: str) -> Response:
        path = data / "live" / f"{cam_id}.jpg"
        if not path.exists():
            raise HTTPException(404, "no frame yet")
        return Response(path.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/stream/{cam_id}")
    async def mjpeg(cam_id: str) -> StreamingResponse:
        """MJPEG for VLC or a browser tab: the latest published frame, about 5 times a second."""
        path = data / "live" / f"{cam_id}.jpg"

        async def gen():
            last = 0.0
            while True:
                try:
                    m = path.stat().st_mtime
                    if m != last:
                        last = m
                        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + path.read_bytes() + b"\r\n"
                except FileNotFoundError:
                    pass
                await asyncio.sleep(0.2)

        return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.get("/api/events")
    def events(camera_id: str | None = None, type: str | None = Query(None, pattern="|".join(EVENT_TYPES)),
               limit: int = Query(50, ge=1, le=500), before_id: int | None = None) -> list[dict]:
        sql, args = "SELECT * FROM events WHERE 1=1", []
        if camera_id:
            sql += " AND camera_id = ?"
            args.append(camera_id)
        if type:
            sql += " AND type = ?"
            args.append(type)
        if before_id:
            sql += " AND id < ?"
            args.append(before_id)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        with db() as con:
            return [{**dict(r), "details": json.loads(r["details"])} for r in con.execute(sql, args)]

    @app.get("/api/events/summary")
    def summary(hours: float = 24) -> dict:
        since = time.time() - hours * 3600
        with db() as con:
            rows = con.execute("SELECT type, COUNT(*) n FROM events WHERE ts >= ? GROUP BY type", (since,)).fetchall()
            lat = [r[0] for r in con.execute(
                "SELECT latency_ms FROM events WHERE ts >= ? AND latency_ms IS NOT NULL ORDER BY latency_ms", (since,))]
        median = lat[len(lat) // 2] if lat else None
        return {"hours": hours, "by_type": {r["type"]: r["n"] for r in rows}, "total": sum(r["n"] for r in rows),
                "event_latency_median_ms": median, "event_latency_samples": len(lat)}

    @app.get("/api/events/{event_id}/snapshot")
    def snapshot(event_id: int) -> FileResponse:
        with db() as con:
            row = con.execute("SELECT snapshot FROM events WHERE id = ?", (event_id,)).fetchone()
        if not row or not row["snapshot"]:
            raise HTTPException(404, "no snapshot for this event")
        return FileResponse(data / "snapshots" / row["snapshot"], media_type="image/jpeg")

    @app.get("/api/config")
    def get_config() -> dict:
        return config().model_dump(mode="json")

    @app.put("/api/config/cameras/{cam_id}")
    def put_rules(cam_id: str, body: CameraRules) -> dict:
        cfg = config()
        cam = next((c for c in cfg.cameras if c.id == cam_id), None)
        if cam is None:
            raise HTTPException(404, f"unknown camera {cam_id!r}")
        ids = [z.id for z in body.zones] + [t.id for t in body.tripwires]
        if len(ids) != len(set(ids)):
            raise HTTPException(422, "zone and tripwire ids must be unique on a camera")
        cam.zones, cam.tripwires = body.zones, body.tripwires
        cfgmod.save(cfg, cfg_path)  # the agent sees the new file within a second
        return cam.model_dump(mode="json")

    @app.get("/api/metrics")
    def metrics() -> dict:
        cams = {}
        device = None
        for c in config().cameras:
            s = live(c.id)
            cams[c.id] = {k: s.get(k) for k in ("status", "fps", "processed", "median_ms", "last_frame_ms", "runtime")}
            device = device or s.get("device")
        return {"cameras": cams, "device": device}

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        records = load_records(results) if results.exists() else []
        dump = lambda r: json.loads(r.model_dump_json())  # noqa: E731
        return {"twin": [dump(r) for r in records if r.is_desktop_twin],
                "device": [dump(r) for r in records if not r.is_desktop_twin]}

    return app


app = create_app()
