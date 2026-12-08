import type { Detection } from "@edge/ui-kit";

/** Draw the current frame with its boxes at full frame resolution and download it as a PNG. */
export function saveAnnotatedFrame(
  source: HTMLImageElement | HTMLVideoElement,
  sentSize: { width: number; height: number },
  detections: readonly Detection[],
): void {
  const width = source instanceof HTMLVideoElement ? source.videoWidth : source.naturalWidth;
  const height = source instanceof HTMLVideoElement ? source.videoHeight : source.naturalHeight;
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d")!;
  ctx.drawImage(source, 0, 0, width, height);

  const k = width / sentSize.width; // detections refer to the (possibly downscaled) frame that was sent
  const unit = Math.max(width / 960, 1);
  ctx.lineWidth = 2 * unit;
  ctx.font = `700 ${17 * unit}px "Rubik Variable", Rubik, sans-serif`;
  ctx.textBaseline = "middle";
  for (const det of detections) {
    const x = det.x1 * k;
    const y = det.y1 * k;
    const w = (det.x2 - det.x1) * k;
    const h = (det.y2 - det.y1) * k;
    ctx.strokeStyle = "#ffffff";
    ctx.strokeRect(x, y, w, h);
    const text = `${det.class_name} ${det.confidence.toFixed(2)}`;
    const tagH = 30 * unit;
    const tagW = ctx.measureText(text).width + 20 * unit;
    const tagY = y - tagH >= 0 ? y - tagH : y;
    ctx.fillStyle = "#212121"; // ink-900, same as the on-screen tag
    ctx.fillRect(x - ctx.lineWidth / 2, tagY, tagW, tagH);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(text, x - ctx.lineWidth / 2 + 10 * unit, tagY + tagH / 2);
  }

  canvas.toBlob((blob) => {
    if (!blob) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `pocketvision-${new Date().toISOString().replace(/[:.]/g, "-")}.png`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }, "image/png");
}
