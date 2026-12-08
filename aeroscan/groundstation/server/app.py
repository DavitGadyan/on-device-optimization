"""AeroScan ground station API. It stores what the vehicle syncs, and shows the live downlink while there is one.

The site photo is the offline basemap: no map tiles are fetched from the internet.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

ROOT = Path(os.environ.get("REPO_ROOT", ".")).resolve()
VEHICLE = ROOT / "aeroscan/data"  # the companion's data (live downlink files, crops, on-board store)
GROUND = ROOT / "aeroscan/data/ground"
SITE = ROOT / "aeroscan/sim/site/pexels-9083321.jpg"
SITE_WIDTH_M = 66.0


class Control(BaseModel):
    perception: bool | None = None
    link: bool | None = None


def create_app() -> FastAPI:
    app = FastAPI(title="AeroScan ground station", version="0.1.0")
    GROUND.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(GROUND / "ground.db", check_same_thread=False)
    db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER, mission TEXT, body TEXT, received REAL, PRIMARY KEY (mission, id))")

    def read(name: str):
        try:
            return json.loads((VEHICLE / "live" / name).read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return None

    def control() -> dict:
        try:
            return json.loads((VEHICLE / "control.json").read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {"perception": True, "link": True}

    @app.get("/api/health")
    def health() -> dict:
        live = read("live.json")
        age = time.time() - live["t"] if live else None
        return {"status": "ok", "project": "aeroscan", "simulation": True, "downlink_age_s": None if age is None else round(age, 1),
                "internet_required": False}

    @app.get("/api/site")
    def site() -> dict:
        import cv2
        h, w = cv2.imread(str(SITE)).shape[:2] if SITE.exists() else (0, 0)
        return {"image": "/api/site.jpg", "width_px": w, "height_px": h, "width_m": SITE_WIDTH_M, "gsd_m": SITE_WIDTH_M / w if w else None,
                "source": "Pexels photo 9083321 (Pexels licence), used as the simulated ground"}

    @app.get("/api/site.jpg")
    def site_jpg() -> FileResponse:
        return FileResponse(SITE, media_type="image/jpeg")

    @app.get("/api/live")
    def live() -> dict:
        live = read("live.json") or {}
        live["health"] = read("health.json")
        live["plan"] = read("plan.json")
        live["control"] = control()
        live["stale"] = not live.get("t") or time.time() - live["t"] > 5
        return live

    @app.get("/api/frame.jpg")
    def frame() -> Response:
        p = VEHICLE / "live" / "frame.jpg"
        if not p.exists():
            raise HTTPException(404, "no downlink frame")
        return Response(p.read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/track")
    def track(mission: str | None = None, limit: int = 4000) -> list[list[float]]:
        p = VEHICLE / "events.db"
        if not p.exists():
            return []
        with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as con:
            m = mission or (con.execute("SELECT mission FROM telemetry ORDER BY ts DESC LIMIT 1").fetchone() or [None])[0]
            rows = con.execute("SELECT north, east, alt_m FROM telemetry WHERE mission = ? ORDER BY ts LIMIT ?", (m, limit)).fetchall()
        return [list(r) for r in rows]

    @app.post("/api/ingest")
    def ingest(batch: list[dict]) -> dict:
        db.executemany("INSERT OR IGNORE INTO events VALUES (?,?,?,?)", [(e["id"], e["mission"], json.dumps(e), time.time()) for e in batch])
        db.commit()
        return {"stored": len(batch)}

    @app.get("/api/events")
    def events(mission: str | None = None) -> list[dict]:
        sql, args = "SELECT body, received FROM events", []
        if mission:
            sql, args = sql + " WHERE mission = ?", [mission]
        rows = db.execute(sql + " ORDER BY received DESC, id DESC LIMIT 500", args).fetchall()
        return [{**json.loads(b), "received": r} for b, r in rows]

    @app.get("/api/crops/{name}")
    def crop(name: str) -> FileResponse:
        p = (VEHICLE / "crops" / name).resolve()
        if p.parent != (VEHICLE / "crops").resolve() or not p.exists():
            raise HTTPException(404, "no such crop")
        return FileResponse(p, media_type="image/jpeg")

    @app.put("/api/control")
    def put_control(body: Control) -> dict:
        c = control()
        c.update({k: v for k, v in body.model_dump().items() if v is not None})
        (VEHICLE / "control.json").write_text(json.dumps(c))
        return c

    @app.get("/api/missions")
    def missions() -> list[dict]:
        d = VEHICLE / "missions"
        return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"), reverse=True)] if d.exists() else []

    @app.get("/api/benchmarks")
    def benchmarks() -> dict:
        p = ROOT / "docs/benchmark-results/aeroscan/evaluation_twin.json"
        return {"evaluation": json.loads(p.read_text()) if p.exists() else None}

    return app


app = create_app()
