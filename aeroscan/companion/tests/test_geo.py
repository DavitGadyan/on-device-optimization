import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aeroscan.geo import Camera, Pose, TelemetryBuffer, ground_to_pixel, lawnmower, pixel_to_ground, yaw_quat  # noqa: E402

CAM = Camera(960, 540, math.radians(70))


def test_lawnmower_covers_area_in_alternating_legs():
    wp = lawnmower(40, 60, 20, 30)
    assert wp[0] == (0, 0, 30) and wp[1] == (60, 0, 30) and wp[2] == (60, 20, 30) and wp[-1][1] == 40


def test_nadir_centre_is_below_the_drone():
    pose = Pose(0, 10, 5, -30, yaw_quat(0.7))
    assert pixel_to_ground(480, 270, CAM, pose) == pytest.approx((10, 5))


def test_image_axes_at_zero_yaw():
    pose = Pose(0, 0, 0, -30, yaw_quat(0.0))
    n, e = pixel_to_ground(960, 270, CAM, pose)  # right edge -> east
    assert e > 0 and abs(n) < 1e-9
    n, e = pixel_to_ground(480, 0, CAM, pose)  # top edge -> north
    assert n > 0 and abs(e) < 1e-9


def test_round_trip_with_roll_and_pitch():
    pose = Pose(0, 3, -4, -25, yaw_quat(1.1, roll=0.08, pitch=-0.05))
    for uv in [(100, 80), (900, 500), (480, 270)]:
        g = pixel_to_ground(*uv, CAM, pose)
        assert ground_to_pixel(*g, CAM, pose) == pytest.approx(uv, abs=1e-6)


def test_telemetry_interpolation_and_no_stale_extrapolation():
    buf = TelemetryBuffer()
    buf.add(Pose(0.0, 0, 0, -30, yaw_quat(0)))
    buf.add(Pose(1.0, 10, 0, -30, yaw_quat(0)))
    assert buf.at(0.25).n == pytest.approx(2.5)
    assert buf.at(1.5) is None


def test_rendered_frame_places_a_site_marker_where_geotagging_says(tmp_path):
    import cv2
    import numpy as np
    from aeroscan.camsim import Site, render
    img = np.full((1000, 1400, 3), 128, np.uint8)
    site = Site(img, 0.05, "test")  # 70 m x 50 m
    x, y = site.ne_to_px(4.0, -6.0)
    cv2.circle(img, (int(x), int(y)), 10, (0, 0, 255), -1)
    pose = Pose(0, 2, -3, -20, yaw_quat(0.6, roll=0.03))
    frame = render(site, CAM, pose)
    u, v = ground_to_pixel(4.0, -6.0, CAM, pose)
    assert frame[int(round(v)), int(round(u))].tolist() == [0, 0, 255]
