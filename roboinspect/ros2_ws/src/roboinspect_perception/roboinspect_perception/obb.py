"""Oriented-box YOLO (Ultralytics OBB head) on ONNX Runtime: (1, 4 + C + 1, anchors) -> boxes with angle."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Obb:
    cx: float
    cy: float
    w: float
    h: float
    angle: float  # radians, image frame
    confidence: float
    class_id: int
    class_name: str


def letterbox(img: np.ndarray, size: int) -> tuple[np.ndarray, float, float, float]:
    import cv2

    h, w = img.shape[:2]
    s = min(size / w, size / h)
    nw, nh = round(w * s), round(h * s)
    out = np.full((size, size, 3), 114, np.uint8)
    top, left = round((size - nh) / 2 - 0.1), round((size - nw) / 2 - 0.1)
    out[top:top + nh, left:left + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    return out, s, left, top


def decode(out: np.ndarray, names: list[str], scale: float, dx: float, dy: float, conf: float = 0.4, iou: float = 0.5) -> list[Obb]:
    pred = out[0].T  # (anchors, 4 + C + 1)
    nc = len(names)
    scores = pred[:, 4:4 + nc]
    cls = scores.argmax(1)
    best = scores[np.arange(len(pred)), cls]
    keep = best >= conf
    pred, cls, best = pred[keep], cls[keep], best[keep]
    order = np.argsort(-best)
    picked: list[Obb] = []
    for i in order:
        cx, cy, w, h = pred[i, :4]
        ang = float(pred[i, 4 + nc])
        o = Obb((cx - dx) / scale, (cy - dy) / scale, w / scale, h / scale, ang, float(best[i]), int(cls[i]), names[int(cls[i])])
        # Class-wise suppression on centre distance: parts do not overlap on the belt.
        if all(p.class_id != o.class_id or np.hypot(p.cx - o.cx, p.cy - o.cy) > 0.5 * min(o.w, o.h) for p in picked):
            picked.append(o)
    return picked


class ObbDetector:
    def __init__(self, path: str, names: list[str], size: int = 416, threads: int = 2) -> None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        self.session = ort.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.names, self.size = names, size

    def detect(self, bgr: np.ndarray, conf: float = 0.4) -> list[Obb]:
        img, s, dx, dy = letterbox(bgr, self.size)
        x = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.session.run(None, {self.input: x})[0]
        return decode(out, self.names, s, dx, dy, conf)
