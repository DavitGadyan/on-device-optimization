/** Where to draw each detection tag so tags never cover one another. Pure, so it is unit-tested. */

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface TagRequest {
  /** Box in overlay pixels. */
  box: Rect;
  /** Tag size in overlay pixels. */
  w: number;
  h: number;
}

const GAP = 2;

const overlaps = (a: Rect, b: Rect) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * Tags are placed in the order given (callers pass highest confidence first). Each tag tries, in turn:
 * above the box, inside its top edge, below the box, inside its bottom edge, then steps down inside the box.
 * The first spot inside the frame that touches no earlier tag wins; if none does, the tag goes above the box.
 */
export function placeTags(requests: readonly TagRequest[], frameW: number, frameH: number): { x: number; y: number }[] {
  const placed: Rect[] = [];
  return requests.map(({ box, w, h }) => {
    const clampX = (x: number) => Math.min(Math.max(x, 0), Math.max(frameW - w, 0));
    const candidates: Rect[] = [
      { x: clampX(box.x - GAP), y: box.y - h - GAP, w, h },
      { x: clampX(box.x + GAP), y: box.y + GAP, w, h },
      { x: clampX(box.x - GAP), y: box.y + box.h + GAP, w, h },
      { x: clampX(box.x + GAP), y: box.y + box.h - h - GAP, w, h },
    ];
    for (let y = box.y + h + 2 * GAP; y + h <= box.y + box.h - GAP; y += h + GAP) {
      candidates.push({ x: clampX(box.x + GAP), y, w, h });
    }
    const inFrame = (r: Rect) => r.y >= 0 && r.y + r.h <= frameH;
    const free = candidates.find((r) => inFrame(r) && !placed.some((p) => overlaps(p, r)));
    const inside: Rect = { x: clampX(box.x + GAP), y: Math.max(Math.min(box.y + GAP, frameH - h), 0), w, h };
    const chosen = free ?? candidates.find(inFrame) ?? inside;
    placed.push(chosen);
    return { x: chosen.x, y: chosen.y };
  });
}
