// Port of foundation/shared/edge_shared/preprocessing.py::letterbox_params, checked
// against the same vectors (foundation/shared/tests/vectors/letterbox.json).

export interface LetterboxParams {
  scale: number;
  newW: number;
  newH: number;
  padLeft: number;
  padTop: number;
}

/** Python's round(): halves go to the nearest even integer. */
export function roundHalfEven(x: number): number {
  const floor = Math.floor(x);
  const diff = x - floor;
  if (diff < 0.5) return floor;
  if (diff > 0.5) return floor + 1;
  return floor % 2 === 0 ? floor : floor + 1;
}

export function letterboxParams(srcW: number, srcH: number, dstW: number, dstH: number): LetterboxParams {
  const scale = Math.min(dstW / srcW, dstH / srcH);
  const newW = roundHalfEven(srcW * scale);
  const newH = roundHalfEven(srcH * scale);
  return {
    scale,
    newW,
    newH,
    padLeft: roundHalfEven((dstW - newW) / 2 - 0.1),
    padTop: roundHalfEven((dstH - newH) / 2 - 0.1),
  };
}

/** How a source frame is fitted into a display box, for mapping boxes onto it. */
export interface FitTransform {
  scale: number;
  dx: number;
  dy: number;
}

export function fitTransform(
  srcW: number,
  srcH: number,
  boxW: number,
  boxH: number,
  fit: "cover" | "contain",
): FitTransform {
  const sx = boxW / srcW;
  const sy = boxH / srcH;
  const scale = fit === "cover" ? Math.max(sx, sy) : Math.min(sx, sy);
  return { scale, dx: (boxW - srcW * scale) / 2, dy: (boxH - srcH * scale) / 2 };
}
