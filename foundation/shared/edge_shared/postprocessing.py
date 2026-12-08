"""Detection decoding shared by every vision runtime.

Two head layouts are supported:

* ``e2e``  - NMS-free head (YOLO26 default): ``(1, N, 6)`` rows of
  ``x1, y1, x2, y2, confidence, class``.
* ``raw``  - classic head (YOLO11): ``(1, 4 + C, A)`` with ``cx, cy, w, h``
  followed by per-class scores; needs NMS.

LiteRT exports emit box coordinates normalised to 0..1; the artifact sidecar
records that in ``boxes_normalized``.
"""

from __future__ import annotations

import numpy as np

from .preprocessing import LetterboxInfo
from .schemas import Detection


def dequantize(x: np.ndarray, quant: tuple[float, int] | None) -> np.ndarray:
    if quant is None or x.dtype in (np.float32, np.float16, np.float64):
        return x.astype(np.float32, copy=False)
    scale, zero_point = quant
    return (x.astype(np.float32) - zero_point) * scale


def iou_one_to_many(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (box[2] - box[0]) * (box[3] - box[1])
    area_b = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    return inter / np.maximum(area_a + area_b - inter, 1e-9)


def nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float, max_det: int = 300) -> np.ndarray:
    """Greedy NMS. Returns kept indices, highest score first."""
    order = np.argsort(-scores, kind="stable")
    keep: list[int] = []
    while order.size and len(keep) < max_det:
        i = order[0]
        keep.append(int(i))
        if order.size == 1:
            break
        rest = order[1:]
        order = rest[iou_one_to_many(boxes[i], boxes[rest]) <= iou_threshold]
    return np.asarray(keep, dtype=np.int64)


def class_aware_nms(
    boxes: np.ndarray, scores: np.ndarray, classes: np.ndarray, iou_threshold: float, max_det: int = 300
) -> np.ndarray:
    """NMS per class via the coordinate-offset trick."""
    if boxes.size == 0:
        return np.empty((0,), dtype=np.int64)
    offset = classes.astype(np.float32)[:, None] * (float(boxes.max()) + 1.0)
    return nms(boxes + offset, scores, iou_threshold, max_det)


def _decode_raw(out: np.ndarray, conf: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pred = out[0] if out.ndim == 3 else out
    if pred.shape[0] < pred.shape[1]:  # (4+C, A) -> (A, 4+C)
        pred = pred.T
    cls_scores = pred[:, 4:]
    classes = cls_scores.argmax(axis=1)
    scores = cls_scores[np.arange(pred.shape[0]), classes]
    mask = scores >= conf
    pred, scores, classes = pred[mask], scores[mask], classes[mask]
    cx, cy, w, h = pred[:, 0], pred[:, 1], pred[:, 2], pred[:, 3]
    boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1)
    return boxes, scores, classes


def _decode_e2e(out: np.ndarray, conf: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pred = out[0] if out.ndim == 3 else out
    mask = pred[:, 4] >= conf
    pred = pred[mask]
    return pred[:, :4], pred[:, 4], pred[:, 5].round().astype(np.int64)


def decode_detections(
    output: np.ndarray,
    info: LetterboxInfo,
    class_names: list[str],
    output_format: str = "e2e",
    boxes_normalized: bool = False,
    conf_threshold: float = 0.25,
    iou_threshold: float = 0.45,
    max_det: int = 300,
    quant: tuple[float, int] | None = None,
) -> list[Detection]:
    """Model output tensor to detections in original-image pixels."""
    out = dequantize(np.asarray(output), quant)
    if output_format == "e2e":
        boxes, scores, classes = _decode_e2e(out, conf_threshold)
    elif output_format == "raw":
        boxes, scores, classes = _decode_raw(out, conf_threshold)
    else:
        raise ValueError(f"unknown output_format {output_format}")
    if boxes.shape[0] == 0:
        return []
    boxes = boxes.astype(np.float32).copy()
    if boxes_normalized:
        boxes[:, [0, 2]] *= info.dst_w
        boxes[:, [1, 3]] *= info.dst_h
    if output_format == "raw":
        keep = class_aware_nms(boxes, scores, classes, iou_threshold, max_det)
    else:
        keep = np.argsort(-scores, kind="stable")[:max_det]
    boxes, scores, classes = boxes[keep], scores[keep], classes[keep]

    boxes[:, [0, 2]] = (boxes[:, [0, 2]] - info.pad_x) / info.scale
    boxes[:, [1, 3]] = (boxes[:, [1, 3]] - info.pad_y) / info.scale
    boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, info.src_w)
    boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, info.src_h)

    detections: list[Detection] = []
    for box, score, cls in zip(boxes, scores, classes):
        if box[2] - box[0] < 1 or box[3] - box[1] < 1:
            continue
        cid = int(cls)
        name = class_names[cid] if 0 <= cid < len(class_names) else str(cid)
        detections.append(
            Detection(
                x1=float(box[0]),
                y1=float(box[1]),
                x2=float(box[2]),
                y2=float(box[3]),
                confidence=float(min(max(score, 0.0), 1.0)),
                class_id=cid,
                class_name=name,
            )
        )
    return detections


def count_by_class(detections: list[Detection]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for det in detections:
        counts[det.class_name] = counts.get(det.class_name, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
