import numpy as np
import pytest
from edge_shared.schemas import Detection
from sentinel_agent.config import Camera, Rules, Tripwire, Zone
from sentinel_agent.geometry import crossing_direction, point_in_polygon
from sentinel_agent.rules import RuleEngine
from sentinel_agent.store import EventStore
from sentinel_agent.tracker import IouTracker

SQUARE = [(0.4, 0.4), (0.6, 0.4), (0.6, 0.6), (0.4, 0.6)]


def det(x1, y1, x2, y2, cls="person", conf=0.9):
    return Detection(x1=x1, y1=y1, x2=x2, y2=y2, confidence=conf, class_id=0, class_name=cls)


def walk(tracker, engine, boxes, t0=0.0, dt=0.2):
    """Feed one box per frame; return all events. Frame is 1000x1000 so pixel/1000 = normalised."""
    events = []
    for i, b in enumerate(boxes):
        tracks = tracker.update([det(*b)], t0 + i * dt, 1000, 1000)
        events += engine.evaluate(tracks, t0 + i * dt)
    return events


def test_point_in_polygon():
    assert point_in_polygon((0.5, 0.5), SQUARE)
    assert not point_in_polygon((0.7, 0.5), SQUARE)


def test_crossing_direction_and_segment_bounds():
    a, b = (0.5, 0.0), (0.5, 1.0)  # vertical line, y down
    assert crossing_direction((0.4, 0.5), (0.6, 0.5), a, b) != 0
    assert crossing_direction((0.4, 0.5), (0.6, 0.5), a, b) == -crossing_direction((0.6, 0.5), (0.4, 0.5), a, b)
    assert crossing_direction((0.4, 0.5), (0.45, 0.5), a, b) == 0
    # crosses the infinite line but outside the segment
    assert crossing_direction((0.4, 0.5), (0.6, 0.5), (0.5, 0.0), (0.5, 0.3)) == 0


def test_tracker_keeps_identity_and_needs_two_hits():
    tr = IouTracker(min_hits=2)
    assert tr.update([det(100, 100, 200, 300)], 0.0, 1000, 1000) == []
    tracks = tr.update([det(105, 102, 205, 302)], 0.2, 1000, 1000)
    assert len(tracks) == 1 and tracks[0].track_id == 1
    assert tracks[0].anchor == pytest.approx((0.155, 0.302))


def test_intrusion_fires_once_then_cooldown():
    cam = Camera(id="c", name="c", source="x", zones=[Zone(id="z", name="Z", polygon=SQUARE)])
    eng = RuleEngine(cam, Rules(cooldown_s=60), set())
    outside = (100, 100, 200, 300)
    inside = (450, 300, 550, 500)  # feet at (0.5, 0.5)
    events = walk(IouTracker(), eng, [outside, outside, inside, inside, inside])
    # The box jumps, so the tracker starts a new track inside; intrusion fires once for it.
    assert [e.type for e in events] == ["intrusion"]


def test_dwell_and_occupancy():
    cam = Camera(id="c", name="c", source="x",
                 zones=[Zone(id="z", name="Z", polygon=SQUARE, kind="occupancy", dwell_s=1.0, max_occupancy=0)])
    eng = RuleEngine(cam, Rules(cooldown_s=60), set())
    inside = (450, 300, 550, 500)
    events = walk(IouTracker(), eng, [inside] * 8)  # 1.4 s inside
    types = [e.type for e in events]
    assert types.count("occupancy") == 1  # deduplicated by cooldown
    assert types.count("dwell") == 1
    assert "intrusion" not in types  # occupancy zones do not raise intrusion


def test_line_crossing_direction_filter():
    wire = Tripwire(id="w", name="W", a=(0.5, 0.0), b=(0.5, 1.0), direction="left_to_right")
    cam = Camera(id="c", name="c", source="x", tripwires=[wire])
    boxes = [(300 + 40 * i, 300, 400 + 40 * i, 500) for i in range(8)]  # walks right across x=0.5
    rightward = walk(IouTracker(), RuleEngine(cam, Rules(), set()), boxes)
    leftward = walk(IouTracker(), RuleEngine(cam, Rules(), set()), list(reversed(boxes)))
    fired = [e.details["direction"] for e in rightward + leftward]
    assert len(fired) == 1 and fired[0] == "left_to_right"


def test_ppe_rule_reports_inactive_without_classes():
    cam = Camera(id="c", name="c", source="x")
    assert RuleEngine(cam, Rules(), {"person"}).ppe_status().startswith("inactive")
    assert RuleEngine(cam, Rules(), {"person", "helmet", "vest"}).ppe_status() == "active"


def test_zone_rejects_pixel_coordinates():
    with pytest.raises(ValueError):
        Zone(id="z", name="Z", polygon=[(10, 10), (20, 10), (20, 20)])


def test_store_and_retention(tmp_path):
    store = EventStore(tmp_path)
    frame = np.zeros((10, 10, 3), np.uint8)
    old = store.add(ts=1000.0, camera_id="c", type="intrusion", zone_id="z", track_id=1, class_name="person", confidence=0.9,
                    model_version="m", latency_ms=12.0, details={}, frame=frame)
    store.add(ts=2_000_000.0, camera_id="c", type="intrusion", zone_id="z", track_id=2, class_name="person", confidence=0.9,
              model_version="m", latency_ms=12.0, details={}, frame=None)
    assert old == 1 and len(list((tmp_path / "snapshots").iterdir())) == 1
    assert store.purge(retention_days=1, now=2_000_000.0) == 1
    assert list((tmp_path / "snapshots").iterdir()) == []


def test_store_is_safe_with_concurrent_cameras(tmp_path):
    import threading
    store = EventStore(tmp_path)

    def write(cam):
        for i in range(50):
            store.add(ts=float(i), camera_id=cam, type="intrusion", zone_id="z", track_id=i, class_name="person",
                      confidence=0.9, model_version="m", latency_ms=1.0, details={}, frame=None)

    threads = [threading.Thread(target=write, args=(c,)) for c in ("a", "b", "c")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert store.db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 150
