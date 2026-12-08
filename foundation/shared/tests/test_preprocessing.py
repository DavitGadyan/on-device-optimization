import json
from pathlib import Path

import numpy as np
import pytest
from edge_shared.preprocessing import PAD_VALUE, letterbox, letterbox_params, preprocess_bgr, to_tensor

VECTORS = json.loads((Path(__file__).parent / "vectors" / "letterbox.json").read_text())


@pytest.mark.parametrize("case", VECTORS, ids=lambda c: f"{c['src_w']}x{c['src_h']}->{c['dst_w']}x{c['dst_h']}")
def test_letterbox_matches_shared_vectors(case):
    """The same vectors are asserted by the Kotlin and TypeScript ports."""
    image = np.zeros((case["src_h"], case["src_w"], 3), dtype=np.uint8)
    boxed, info = letterbox(image, case["dst_w"], case["dst_h"])
    assert boxed.shape == (case["dst_h"], case["dst_w"], 3)
    assert info.scale == pytest.approx(case["scale"], rel=1e-9)
    assert (info.pad_x, info.pad_y) == (case["pad_left"], case["pad_top"])
    _, new_w, new_h = letterbox_params(case["src_w"], case["src_h"], case["dst_w"], case["dst_h"])
    assert (new_w, new_h) == (case["new_w"], case["new_h"])


def test_letterbox_pads_with_grey_and_keeps_content():
    image = np.full((100, 200, 3), 255, dtype=np.uint8)
    boxed, info = letterbox(image, 640, 640)
    assert info.pad_y == 160 and info.pad_x == 0
    assert (boxed[:160] == PAD_VALUE).all() and (boxed[480:] == PAD_VALUE).all()
    assert (boxed[160:480] == 255).all()


def test_to_tensor_layouts_and_range():
    rgb = np.random.default_rng(0).integers(0, 256, (32, 48, 3), dtype=np.uint8)
    nchw = to_tensor(rgb, "NCHW")
    nhwc = to_tensor(rgb, "NHWC")
    assert nchw.shape == (1, 3, 32, 48) and nhwc.shape == (1, 32, 48, 3)
    assert nchw.dtype == np.float32 and 0.0 <= nchw.min() and nchw.max() <= 1.0
    np.testing.assert_array_equal(nchw[0].transpose(1, 2, 0), nhwc[0])


def test_to_tensor_quantized_roundtrip():
    rgb = np.random.default_rng(1).integers(0, 256, (8, 8, 3), dtype=np.uint8)
    scale, zero_point = 1 / 255.0, -128
    q = to_tensor(rgb, "NHWC", "int8", (scale, zero_point))
    assert q.dtype == np.int8
    restored = (q.astype(np.float32) - zero_point) * scale * 255.0
    np.testing.assert_allclose(restored[0], rgb, atol=0.51)
    with pytest.raises(ValueError):
        to_tensor(rgb, "NHWC", "int8")


def test_preprocess_bgr_swaps_channels():
    bgr = np.zeros((64, 64, 3), dtype=np.uint8)
    bgr[..., 0] = 255  # blue
    tensor, _ = preprocess_bgr(bgr, 64, 64)
    assert tensor[0, 2].min() == 1.0 and tensor[0, 0].max() == 0.0
