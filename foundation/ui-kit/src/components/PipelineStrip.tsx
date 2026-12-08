import { formatMs, NOT_MEASURED } from "../format";

export interface PipelineStage {
  key: string;
  label: string;
  /** Measured duration of this stage for the last frame, or null before any frame. */
  ms: number | null;
}

export interface PipelineStripProps {
  stages: readonly PipelineStage[];
  /** Key of the stage to fill in charcoal, normally the model call. */
  emphasis?: string;
  /** Text for a stage with no measurement yet. */
  emptyText?: string;
  label?: string;
}

/** The frame's journey as layout: each stage a column with its own latency and share of the total. */
export function PipelineStrip({ stages, emphasis, emptyText = NOT_MEASURED, label = "Frame pipeline" }: PipelineStripProps) {
  const total = stages.reduce((sum, s) => sum + (s.ms ?? 0), 0);
  return (
    <ol className="ek-pipeline ek-card" aria-label={label} style={{ ["--stages" as string]: stages.length }}>
      {stages.map((stage) => {
        const text = formatMs(stage.ms);
        const share = total > 0 && stage.ms != null ? stage.ms / total : 0;
        return (
          <li className="ek-stage" key={stage.key} data-emphasis={stage.key === emphasis}>
            <div className="ek-stage__label">{stage.label}</div>
            {text == null ? (
              <div className="ek-stage__value" data-empty="true">{emptyText}</div>
            ) : (
              <div className="ek-stage__value">
                {text} <abbr title="milliseconds" style={{ textDecoration: "none" }}>ms</abbr>
              </div>
            )}
            <div
              className="ek-stage__bar"
              role="meter"
              aria-label={`${stage.label} share of frame time`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(share * 100)}
            >
              <span style={{ transform: `scaleX(${Math.max(share, text == null ? 0 : 0.02)})` }} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}
