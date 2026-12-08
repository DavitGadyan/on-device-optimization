import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aeroscan.store import EventStore, blur_people  # noqa: E402


def ev(i, ts=1000.0):
    return {"mission": "m1", "ts": ts, "frame_ts": ts + i, "class_name": "person", "confidence": 0.8, "north": 1.0, "east": 2.0,
            "lat": None, "lon": None, "alt_m": 30.0, "roll_deg": 0, "pitch_deg": 0, "yaw_deg": 0, "model_version": "m", "latency_ms": 50.0}


def test_store_and_forward_keeps_events_until_confirmed(tmp_path):
    s = EventStore(tmp_path)
    for i in range(7):
        s.add(ev(i), None, blur=False)
    assert s.sync(lambda batch: False) == 0  # link down: nothing marked
    got = []
    assert s.sync(lambda batch: got.extend(batch) or True, batch=3) == 7
    assert [g["frame_ts"] for g in got] == sorted(g["frame_ts"] for g in got)
    assert s.sync(lambda b: True) == 0


def test_people_crops_are_blurred_and_retention_spares_unsent(tmp_path):
    s = EventStore(tmp_path)
    rng = np.random.default_rng(0)
    crop = rng.integers(0, 255, (96, 64, 3), dtype=np.uint8)
    assert np.abs(blur_people(crop).astype(int) - crop).mean() > 20
    s.add(ev(0, ts=0.0), crop, blur=True)
    assert s.purge(retention_days=1, now=10 * 86400) == 0  # unsent: kept
    s.sync(lambda b: True)
    assert s.purge(retention_days=1, now=10 * 86400) == 1
    assert list((tmp_path / "crops").iterdir()) == []
