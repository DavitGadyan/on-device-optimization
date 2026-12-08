import type { ReactNode } from "react";
import {
  AppBar,
  CountList,
  FeedStage,
  PipelineStrip,
  SectionTitle,
  StatusPill,
  countByClass,
  type Detection,
  type Tone,
} from "@edge/ui-kit";

export interface StageTimings {
  captureMs: number | null;
  letterboxMs: number | null;
  inferenceMs: number | null;
  decodeMs: number | null;
  overlayMs: number | null;
}

export interface ScreenProps {
  identity: readonly string[];
  pillTone: Tone;
  pillTitle: string;
  /** Visible pill text; the state must be readable, not only a dot colour. */
  pillLabel?: string;
  /** Words over the strip saying what its numbers describe. */
  stripLabel?: string;
  media: ReactNode;
  sourceSize: { width: number; height: number } | null;
  detections: readonly Detection[];
  timings: StageTimings;
  feedSlot?: ReactNode;
  countsEmpty?: string;
  /** Row order override; defaults to largest count first, then alphabetical. */
  counts?: readonly (readonly [string, number])[];
  children?: ReactNode;
}

/** First viewport: what is running, the feed, the counts, and the frame's journey with its latency. */
export function Screen({ identity, pillTone, pillTitle, pillLabel = "Desktop twin", stripLabel, media, sourceSize, detections, timings, feedSlot, countsEmpty, counts, children }: ScreenProps) {
  return (
    <>
      <AppBar name="PocketVision" identity={identity} end={<StatusPill label={pillLabel} tone={pillTone} title={pillTitle} />} />
      <main>
        <div className="pv-stage">
          <FeedStage className="pv-feed" label="Camera feed" sourceSize={sourceSize} detections={detections} slot={feedSlot}>
            {media}
          </FeedStage>
          <section className="pv-counts ek-card" aria-labelledby="counts-title">
            <SectionTitle id="counts-title">Counts</SectionTitle>
            <div className="pv-counts__list" aria-live="polite">
              <CountList counts={counts ?? countByClass(detections)} empty={countsEmpty} />
            </div>
          </section>
        </div>
        <div className="pv-strip">
          {stripLabel && <p className="pv-strip__label">{stripLabel}</p>}
          <PipelineStrip
            emphasis="inference"
            emptyText="waiting for a frame"
            stages={[
              { key: "capture", label: "Capture", ms: timings.captureMs },
              { key: "letterbox", label: "Letterbox", ms: timings.letterboxMs },
              { key: "inference", label: "Inference", ms: timings.inferenceMs },
              { key: "decode", label: "Decode", ms: timings.decodeMs },
              { key: "overlay", label: "Overlay", ms: timings.overlayMs },
            ]}
          />
        </div>
        {children}
      </main>
    </>
  );
}
