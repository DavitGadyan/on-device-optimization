import { describe, expect, it } from "vitest";
import vectors from "../../shared/tests/vectors/letterbox.json";
import { fitTransform, letterboxParams, roundHalfEven } from "./letterbox";

describe("letterboxParams", () => {
  it.each(vectors)("matches the shared vector $src_w x $src_h -> $dst_w x $dst_h", (v) => {
    const p = letterboxParams(v.src_w, v.src_h, v.dst_w, v.dst_h);
    expect(p.scale).toBeCloseTo(v.scale, 12);
    expect([p.newW, p.newH, p.padLeft, p.padTop]).toEqual([v.new_w, v.new_h, v.pad_left, v.pad_top]);
  });

  it("rounds halves to even like Python", () => {
    expect([0.5, 1.5, 2.5, -0.5, 2.4, 2.6].map(roundHalfEven)).toEqual([0, 2, 2, 0, 2, 3]);
  });
});

describe("fitTransform", () => {
  it("cover crops the long side and centres", () => {
    const t = fitTransform(1344, 752, 862, 428, "cover");
    expect(t.scale).toBeCloseTo(862 / 1344, 9);
    expect(t.dx).toBeCloseTo(0, 9);
    expect(t.dy).toBeCloseTo((428 - 752 * (862 / 1344)) / 2, 9);
  });

  it("contain letterboxes and centres", () => {
    const t = fitTransform(1000, 500, 400, 400, "contain");
    expect(t).toEqual({ scale: 0.4, dx: 0, dy: 100 });
  });
});
