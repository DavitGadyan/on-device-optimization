import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "sentineledge/api"), str(ROOT / "sentineledge/edge-agent")]

from sentinel_agent.store import EventStore  # noqa: E402
from sentinel_api.app import create_app  # noqa: E402


@pytest.fixture
def client(tmp_path):
    cfg = tmp_path / "site.json"
    shutil.copy(ROOT / "sentineledge/configs/demo.json", cfg)
    store = EventStore(tmp_path)
    store.add(ts=time.time(), camera_id="aisle-3", type="intrusion", zone_id="forklift-lane", track_id=4, class_name="person",
              confidence=0.88, model_version="yolo26n-coco-x", latency_ms=95.0, details={"zone": "Forklift lane"},
              frame=np.zeros((8, 8, 3), np.uint8))
    (tmp_path / "live").mkdir()
    live = {"aisle-3": {"status": "live", "heartbeat": time.time(), "fps": 4.8},
            "workshop": {"status": "live", "heartbeat": time.time() - 60}}
    for cam, state in live.items():
        (tmp_path / "live" / f"{cam}.json").write_text(json.dumps({"camera_id": cam, **state}))
    return TestClient(create_app(tmp_path, cfg, tmp_path / "results")), cfg


def test_health_and_camera_staleness(client):
    c, _ = client
    h = c.get("/api/health").json()
    assert h["cameras"] == 2 and h["cameras_live"] == 1 and h["internet_required"] is False
    cams = {x["id"]: x for x in c.get("/api/cameras").json()}
    assert cams["aisle-3"]["status"] == "live"
    assert cams["workshop"]["status"] == "agent not running"


def test_events_filters_and_snapshot(client):
    c, _ = client
    ev = c.get("/api/events", params={"type": "intrusion"}).json()
    assert len(ev) == 1 and ev[0]["details"]["zone"] == "Forklift lane"
    assert c.get("/api/events", params={"camera_id": "workshop"}).json() == []
    assert c.get(f"/api/events/{ev[0]['id']}/snapshot").status_code == 200
    assert c.get("/api/events", params={"type": "bogus"}).status_code == 422
    s = c.get("/api/events/summary").json()
    assert s["total"] == 1 and s["event_latency_median_ms"] == 95.0


def test_zone_edit_validates_and_persists(client):
    c, cfg = client
    body = {"zones": [{"id": "dock", "name": "Dock", "polygon": [[0.1, 0.1], [0.3, 0.1], [0.3, 0.3]]}], "tripwires": []}
    assert c.put("/api/config/cameras/aisle-3", json=body).status_code == 200
    saved = json.loads(cfg.read_text())
    assert saved["cameras"][0]["zones"][0]["id"] == "dock"
    bad = {"zones": [{"id": "dock", "name": "Dock", "polygon": [[10, 10], [30, 10], [30, 30]]}], "tripwires": []}
    assert c.put("/api/config/cameras/aisle-3", json=bad).status_code == 422
    dup = {"zones": body["zones"], "tripwires": [{"id": "dock", "name": "L", "a": [0, 0], "b": [1, 1]}]}
    assert c.put("/api/config/cameras/aisle-3", json=dup).status_code == 422
    assert c.put("/api/config/cameras/nope", json=body).status_code == 404


def test_unknown_camera_and_missing_frame(client):
    c, _ = client
    assert c.get("/api/live/nope").status_code == 404
    assert c.get("/api/frame/aisle-3.jpg").status_code == 404
