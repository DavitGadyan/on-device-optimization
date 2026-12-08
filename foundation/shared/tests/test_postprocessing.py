import numpy as np
import pytest
from edge_shared.postprocessing import (
    class_aware_nms,
    count_by_class,
    decode_detections,
    dequantize,
    iou_one_to_many,
    nms,
)
from edge_shared.preprocessing import LetterboxInfo

NAMES = ["person", "car", "dog"]
# 1280x720 frame letterboxed into 640x640: scale 0.5, 140 px bars top and bottom.
INFO = LetterboxInfo(scale=0.5, pad_x=0.0, pad_y=140.0, src_w=1280, src_h=720, dst_w=640, dst_h=640)


def test_iou():
    box = np.array([0, 0, 10, 10], dtype=np.float32)
    others = np.array([[0, 0, 10, 10], [5, 0, 15, 10], [20, 20, 30, 30]], dtype=np.float32)
    np.testing.assert_allclose(iou_one_to_many(box, others), [1.0, 1 / 3, 0.0], atol=1e-6)


def test_nms_suppresses_overlaps_and_orders_by_score():
    boxes = np.array([[0, 0, 10, 10], [1, 1, 11, 11], [50, 50, 60, 60]], dtype=np.float32)
    scores = np.array([0.6, 0.9, 0.5], dtype=np.float32)
    assert nms(boxes, scores, 0.5).tolist() == [1, 2]


def test_class_aware_nms_keeps_same_box_of_other_class():
    boxes = np.array([[0, 0, 10, 10], [0, 0, 10, 10]], dtype=np.float32)
    scores = np.array([0.9, 0.8], dtype=np.float32)
    assert sorted(class_aware_nms(boxes, scores, np.array([0, 1]), 0.5).tolist()) == [0, 1]
    assert class_aware_nms(boxes, scores, np.array([1, 1]), 0.5).tolist() == [0]


def test_decode_e2e_maps_back_to_source_pixels():
    out = np.zeros((1, 300, 6), dtype=np.float32)
    out[0, 0] = [100, 240, 300, 440, 0.9, 1]   # car
    out[0, 1] = [0, 140, 640, 500, 0.5, 0]     # person, full width
    out[0, 2] = [10, 150, 20, 160, 0.1, 2]     # below threshold
    dets = decode_detections(out, INFO, NAMES, "e2e", conf_threshold=0.25)
    assert [d.class_name for d in dets] == ["car", "person"]
    car = dets[0]
    assert (car.x1, car.y1, car.x2, car.y2) == pytest.approx((200, 200, 600, 600))
    assert dets[1].x2 == pytest.approx(1280) and dets[1].y1 == pytest.approx(0)


def test_decode_e2e_normalized_boxes_equal_pixel_boxes():
    px = np.zeros((1, 4, 6), dtype=np.float32)
    px[0, 0] = [100, 240, 300, 440, 0.9, 1]
    norm = px.copy()
    norm[0, :, :4] /= 640.0
    a = decode_detections(px, INFO, NAMES, "e2e")
    b = decode_detections(norm, INFO, NAMES, "e2e", boxes_normalized=True)
    assert a[0].model_dump() == pytest.approx(b[0].model_dump())


def test_decode_raw_applies_nms_and_handles_both_axis_orders():
    anchors = 8400
    out = np.zeros((1, 4 + len(NAMES), anchors), dtype=np.float32)
    out[0, :, 0] = [320, 320, 100, 100, 0.0, 0.9, 0.0]   # car
    out[0, :, 1] = [322, 321, 100, 100, 0.0, 0.8, 0.0]   # duplicate car
    out[0, :, 2] = [100, 200, 40, 40, 0.7, 0.0, 0.0]     # person
    dets = decode_detections(out, INFO, NAMES, "raw")
    assert [d.class_name for d in dets] == ["car", "person"]
    assert dets[0].confidence == pytest.approx(0.9)
    swapped = decode_detections(out.transpose(0, 2, 1), INFO, NAMES, "raw")
    assert [d.model_dump() for d in swapped] == [d.model_dump() for d in dets]


def test_decode_clips_to_image_and_drops_degenerate_boxes():
    out = np.zeros((1, 2, 6), dtype=np.float32)
    out[0, 0] = [-50, 100, 700, 600, 0.9, 0]      # spills past every edge
    out[0, 1] = [300, 300, 300.2, 300.2, 0.9, 0]  # sub-pixel
    dets = decode_detections(out, INFO, NAMES, "e2e")
    assert len(dets) == 1
    d = dets[0]
    assert (d.x1, d.y1, d.x2, d.y2) == pytest.approx((0, 0, 1280, 720))


def test_decode_empty_and_unknown_class():
    assert decode_detections(np.zeros((1, 300, 6), np.float32), INFO, NAMES) == []
    out = np.zeros((1, 1, 6), dtype=np.float32)
    out[0, 0] = [100, 240, 300, 440, 0.9, 7]
    assert decode_detections(out, INFO, NAMES)[0].class_name == "7"
    with pytest.raises(ValueError):
        decode_detections(out, INFO, NAMES, "nope")


def test_dequantize_int8_output():
    q = np.array([[-128, 0, 127]], dtype=np.int8)
    np.testing.assert_allclose(dequantize(q, (1 / 255, -128)), [[0.0, 128 / 255, 1.0]], atol=1e-6)
    f = np.ones((2,), np.float32)
    assert dequantize(f, (0.5, 3)) is f


def test_count_by_class_sorted_by_count():
    out = np.zeros((1, 3, 6), dtype=np.float32)
    out[0, 0] = [100, 240, 200, 340, 0.9, 1]
    out[0, 1] = [300, 240, 400, 340, 0.9, 1]
    out[0, 2] = [450, 240, 550, 340, 0.9, 0]
    assert list(count_by_class(decode_detections(out, INFO, NAMES)).items()) == [("car", 2), ("person", 1)]
