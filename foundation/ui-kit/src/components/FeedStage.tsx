import { useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { fitTransform } from "../letterbox";
import { placeTags } from "../tags";
import type { Detection } from "../types";

export interface FeedStageProps {
  /** The media element(s): an <img>, <video> or <canvas>. */
  children: ReactNode;
  /** Pixel size of the frame the detections refer to. */
  sourceSize: { width: number; height: number } | null;
  detections: readonly Detection[];
  fit?: "cover" | "contain";
  /** Centre slot for idle, permission and error states. */
  slot?: ReactNode;
  /** Corner controls drawn over the feed. */
  controls?: ReactNode;
  label: string;
  style?: CSSProperties;
  className?: string;
}

/** Camera, video or image with detection boxes mapped onto it. The feed is the subject; nothing covers it. */
export function FeedStage({ children, sourceSize, detections, fit = "cover", slot, controls, label, style, className }: FeedStageProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<{ w: number; h: number } | null>(null);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => setBox({ w: el.clientWidth, h: el.clientHeight });
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const transform = box && sourceSize ? fitTransform(sourceSize.width, sourceSize.height, box.w, box.h, fit) : null;

  return (
    <figure ref={ref} className={`ek-feed${className ? ` ${className}` : ""}`} data-fit={fit} aria-label={label} style={style}>
      <div className="ek-feed__media">{children}</div>
      {transform && box && (
        <div className="ek-feed__overlay">
          {(() => {
            const shown = detections
              .map((det) => {
                const left = Math.max(det.x1 * transform.scale + transform.dx, 0);
                const top = Math.max(det.y1 * transform.scale + transform.dy, 0);
                const right = Math.min(det.x2 * transform.scale + transform.dx, box.w);
                const bottom = Math.min(det.y2 * transform.scale + transform.dy, box.h);
                return { det, rect: { x: left, y: top, w: right - left, h: bottom - top }, text: `${det.class_name} ${det.confidence.toFixed(2)}` };
              })
              .filter((item) => item.rect.w >= 4 && item.rect.h >= 4)
              .sort((a, b) => b.det.confidence - a.det.confidence);
            const metrics = tagMetrics(ref.current);
            const spots = placeTags(
              shown.map((item) => ({ box: item.rect, w: metrics.width(item.text), h: metrics.height })),
              box.w,
              box.h,
            );
            return (
              <>
                {shown.map(({ det, rect }, i) => (
                  <div
                    key={`box-${det.class_id}-${i}`}
                    className="ek-feed__box"
                    style={{ left: rect.x, top: rect.y, width: rect.w, height: rect.h }}
                  />
                ))}
                {shown.map(({ det, text }, i) => (
                  <span key={`tag-${det.class_id}-${i}`} className="ek-feed__tag" style={{ left: spots[i]?.x ?? 0, top: spots[i]?.y ?? 0 }}>
                    {text}
                  </span>
                ))}
              </>
            );
          })()}
        </div>
      )}
      {slot && <div className="ek-feed__slot">{slot}</div>}
      {controls}
      <figcaption className="ek-visually-hidden">
        {detections.length === 0
          ? `${label}: no detections`
          : `${label}: ${detections.map((d) => d.class_name).join(", ")}`}
      </figcaption>
    </figure>
  );
}

let measureCanvas: HTMLCanvasElement | null = null;

/** Tag size from the tag's own computed style, so placement follows the type scale. */
function tagMetrics(scope: HTMLElement | null): { width: (text: string) => number; height: number } {
  const root = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const probe = scope?.querySelector<HTMLElement>(".ek-feed__tag");
  const style = probe ? getComputedStyle(probe) : null;
  const fontSize = style ? parseFloat(style.fontSize) : 1.0625 * root;
  const height = style ? probe!.offsetHeight || 1.875 * root : 1.875 * root;
  const padding = style ? parseFloat(style.paddingLeft) + parseFloat(style.paddingRight) : 1.25 * root;
  const family = style?.fontFamily ?? getComputedStyle(document.body).fontFamily;
  measureCanvas ??= document.createElement("canvas");
  const ctx = measureCanvas.getContext("2d");
  if (ctx) ctx.font = `700 ${fontSize}px ${family}`;
  return {
    height,
    width: (text) => Math.ceil((ctx ? ctx.measureText(text).width : text.length * fontSize * 0.6) + padding + 2),
  };
}
