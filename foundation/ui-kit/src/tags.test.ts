import { describe, expect, it } from "vitest";
import { placeTags } from "./tags";

const hit = (a: { x: number; y: number }, b: { x: number; y: number }, w: number, h: number) =>
  a.x < b.x + w && b.x < a.x + w && a.y < b.y + h && b.y < a.y + h;

describe("placeTags", () => {
  it("puts a lone tag above its box", () => {
    const p = placeTags([{ box: { x: 100, y: 100, w: 80, h: 80 }, w: 60, h: 20 }], 400, 300)[0]!;
    expect(p).toEqual({ x: 98, y: 78 });
  });

  it("moves a tag inside when the box touches the top edge", () => {
    const p = placeTags([{ box: { x: 10, y: 5, w: 80, h: 80 }, w: 60, h: 20 }], 400, 300)[0]!;
    expect(p.y).toBeGreaterThanOrEqual(0);
    expect(p.y).toBe(7);
  });

  it("keeps two neighbouring tags apart", () => {
    const req = [
      { box: { x: 100, y: 100, w: 60, h: 150 }, w: 90, h: 20 },
      { box: { x: 130, y: 110, w: 60, h: 150 }, w: 90, h: 20 },
    ];
    const [a, b] = placeTags(req, 400, 300) as [{ x: number; y: number }, { x: number; y: number }];
    expect(hit(a, b, 90, 20)).toBe(false);
  });

  it("keeps tags inside the frame horizontally", () => {
    const p = placeTags([{ box: { x: 380, y: 100, w: 20, h: 40 }, w: 60, h: 20 }], 400, 300)[0]!;
    expect(p.x + 60).toBeLessThanOrEqual(400);
  });
});
