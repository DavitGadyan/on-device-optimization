import { describe, expect, it } from "vitest";
import { countByClass, formatBytes, formatMs, median, percentile } from "./format";

describe("format", () => {
  it("formats latency without false precision", () => {
    expect(formatMs(18.44)).toBe("18.4");
    expect(formatMs(137.9)).toBe("138");
    expect(formatMs(null)).toBeNull();
    expect(formatMs(Number.NaN)).toBeNull();
  });

  it("formats sizes", () => {
    expect(formatBytes(5_432_100)).toBe("5.43 MB");
    expect(formatBytes(12_345_678)).toBe("12.3 MB");
    expect(formatBytes(null)).toBeNull();
  });

  it("matches numpy percentile on 1..100", () => {
    const values = Array.from({ length: 100 }, (_, i) => i + 1);
    expect(median(values)).toBeCloseTo(50.5, 9);
    expect(percentile(values, 90)).toBeCloseTo(90.1, 9);
    expect(percentile(values, 95)).toBeCloseTo(95.05, 9);
    expect(percentile([], 95)).toBeNull();
  });

  it("counts classes, largest first then alphabetical", () => {
    const dets = ["cup", "bottle", "bottle", "laptop"].map((class_name) => ({ class_name }));
    expect(countByClass(dets)).toEqual([["bottle", 2], ["cup", 1], ["laptop", 1]]);
  });
});
