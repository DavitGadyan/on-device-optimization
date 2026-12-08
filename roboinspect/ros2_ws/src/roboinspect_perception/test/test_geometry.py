import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from roboinspect_perception.geometry import Extrinsics, Gate, Intrinsics, image_angle_to_yaw, pixel_to_plane, plane_to_pixel  # noqa: E402

K = Intrinsics.from_fov(640, 480, math.radians(60))
E = Extrinsics.looking_down(0.5, 0.0, 1.0, yaw=0.3)


def test_round_trip_pixel_plane_pixel():
    for u, v in [(320, 240), (10, 10), (600, 400), (100, 450)]:
        p = pixel_to_plane(u, v, K, E, plane_z=0.05)
        assert p is not None and p[2] == pytest.approx(0.05)
        assert plane_to_pixel(p, K, E) == pytest.approx((u, v), abs=1e-6)


def test_image_centre_is_below_camera():
    p = pixel_to_plane(K.cx, K.cy, K, E, 0.0)
    assert p[:2] == pytest.approx([0.5, 0.0], abs=1e-9)


def test_yaw_mapping_is_consistent_with_projection():
    # A line on the belt along base +x, projected into the image, must come back as yaw 0.
    a, b = plane_to_pixel(np.array([0.5, 0.0, 0.0]), K, E), plane_to_pixel(np.array([0.6, 0.0, 0.0]), K, E)
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    assert image_angle_to_yaw(a[0], a[1], angle, K, E, 0.0) == pytest.approx(0.0, abs=1e-6)


def test_gate_refuses_stale_low_confidence_and_out_of_reach():
    g = Gate()
    assert g.check(0.9, 0.1, (0.5, 0.0)) == (True, "pick")
    assert not g.check(0.9, 1.2, (0.5, 0.0))[0]
    assert not g.check(0.3, 0.1, (0.5, 0.0))[0]
    assert not g.check(0.9, 0.1, (1.5, 0.0))[0]
    assert not g.check(0.9, 0.1, None)[0]


def test_symmetric_yaw_errors_and_matching():
    from roboinspect_perception.errors import match, yaw_error_deg
    assert yaw_error_deg(181, 1, "bracket") == pytest.approx(0)
    assert yaw_error_deg(95, 0, "block") == pytest.approx(5)
    assert yaw_error_deg(10, 0, "cap") is None
    truth = [{"name": "a", "class": "cap", "x": 0.5, "y": 0.0, "yaw": 0}, {"name": "b", "class": "block", "x": 0.52, "y": 0.0, "yaw": 0}]
    part, d = match({"class": "block", "xyz": [0.525, 0.0, 0.4]}, truth)
    assert part["name"] == "b" and d == pytest.approx(0.005)
    assert match({"class": "bracket", "xyz": [0.5, 0, 0.4]}, truth) is None
