"""Image preprocessing used by every vision runtime.

The Android (Kotlin) and browser pipelines implement the same letterbox
arithmetic and are checked against the vectors in ``foundation/shared/tests/vectors``.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

PAD_VALUE = 114


@dataclass(frozen=True)
class LetterboxInfo:
    """How an image was mapped into the model input, so boxes can be mapped back."""

    scale: float
    pad_x: float
    pad_y: float
    src_w: int
    src_h: int
    dst_w: int
    dst_h: int


def letterbox_params(src_w: int, src_h: int, dst_w: int, dst_h: int) -> tuple[LetterboxInfo, int, int]:
    """Pure arithmetic of the letterbox; shared verbatim with the Kotlin port.

    Returns the info plus the resized (unpadded) width and height.
    """
    scale = min(dst_w / src_w, dst_h / src_h)
    new_w = int(round(src_w * scale))
    new_h = int(round(src_h * scale))
    pad_x = (dst_w - new_w) / 2.0
    pad_y = (dst_h - new_h) / 2.0
    return LetterboxInfo(scale, pad_x, pad_y, src_w, src_h, dst_w, dst_h), new_w, new_h


def letterbox(image: np.ndarray, dst_w: int, dst_h: int) -> tuple[np.ndarray, LetterboxInfo]:
    """Resize keeping aspect ratio and pad to ``dst_w x dst_h`` with grey (114)."""
    src_h, src_w = image.shape[:2]
    info, new_w, new_h = letterbox_params(src_w, src_h, dst_w, dst_h)
    if (new_w, new_h) != (src_w, src_h):
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    # Same rounding as Ultralytics: the -0.1/+0.1 bias puts the odd pixel bottom/right.
    top = int(round(info.pad_y - 0.1))
    left = int(round(info.pad_x - 0.1))
    canvas = np.full((dst_h, dst_w, 3), PAD_VALUE, dtype=np.uint8)
    canvas[top : top + new_h, left : left + new_w] = image
    return canvas, LetterboxInfo(info.scale, float(left), float(top), src_w, src_h, dst_w, dst_h)


def to_tensor(
    rgb: np.ndarray,
    layout: str = "NCHW",
    dtype: str = "float32",
    quant: tuple[float, int] | None = None,
) -> np.ndarray:
    """Turn a letterboxed RGB uint8 image into the model's input tensor.

    ``quant`` is the (scale, zero_point) of a fully quantized input tensor.
    """
    if dtype in ("float32", "float16"):
        x = rgb.astype(np.float32) / 255.0
        if dtype == "float16":
            x = x.astype(np.float16)
    elif dtype in ("uint8", "int8"):
        if quant is None:
            raise ValueError("quantized input needs (scale, zero_point)")
        scale, zero_point = quant
        real = rgb.astype(np.float32) / 255.0
        info = np.iinfo(dtype)
        x = np.clip(np.round(real / scale + zero_point), info.min, info.max).astype(dtype)
    else:
        raise ValueError(f"unsupported input dtype {dtype}")
    if layout == "NCHW":
        x = np.transpose(x, (2, 0, 1))
    elif layout != "NHWC":
        raise ValueError(f"unsupported layout {layout}")
    return np.ascontiguousarray(x[None])


def preprocess_bgr(
    bgr: np.ndarray,
    dst_w: int,
    dst_h: int,
    layout: str = "NCHW",
    dtype: str = "float32",
    quant: tuple[float, int] | None = None,
) -> tuple[np.ndarray, LetterboxInfo]:
    """OpenCV BGR frame to model tensor."""
    boxed, info = letterbox(bgr, dst_w, dst_h)
    rgb = cv2.cvtColor(boxed, cv2.COLOR_BGR2RGB)
    return to_tensor(rgb, layout, dtype, quant), info
