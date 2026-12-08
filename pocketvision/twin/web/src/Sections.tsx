import {
  Button,
  Measured,
  Notice,
  SectionTitle,
  formatBytes,
  formatFixed,
  formatMs,
  type BenchmarkRecord,
} from "@edge/ui-kit";
import type { BenchmarksResponse, ModelEntry, ModelsResponse } from "./api";

export const P95_MIN_FRAMES = 20;

export interface SessionSummary {
  frames: number;
  elapsedS: number;
  inferenceMedianMs: number | null;
  /** Only reported from P95_MIN_FRAMES frames on; fewer frames do not make a percentile. */
  inferenceP95Ms: number | null;
  /** Frames behind the median and p95. */
  samples: number;
  peak: [string, number][];
  transportMs: number | null;
  modelVersion: string | null;
}

interface SectionsProps {
  models: ModelsResponse | null;
  benchmarks: BenchmarksResponse | null;
  loadError: string | null;
  summary: SessionSummary;
  onRunBenchmark: () => void;
  benchmarking: boolean;
  canBenchmark: boolean;
}

const date = (iso: string) => new Date(iso).toISOString().slice(0, 16).replace("T", " ") + " UTC";

function latestFor(records: readonly BenchmarkRecord[], sha: string): BenchmarkRecord | null {
  return records.find((r) => r.artifact_sha256 === sha && r.kind === "model_only") ?? null;
}

function VariantRows({ models, records, twin }: { models: readonly ModelEntry[]; records: readonly BenchmarkRecord[]; twin: boolean }) {
  const noteId = twin ? "latency-note-twin" : "latency-note-device";
  const where = twin ? "Runtime" : "Device and runtime";
  return (
    <>
      <p className="ek-table-note" id={noteId}>
        {twin
          ? "Model-only latency on this development machine. Not a device result."
          : "Model-only latency recorded on a named target device."}
      </p>
      <div className="ek-table-wrap">
        <table className="ek-table" data-stack="true" aria-describedby={noteId}>
          <thead>
            <tr>
              <th scope="col">Variant</th>
              <th scope="col">{where}</th>
              <th scope="col" data-num="true">Median</th>
              <th scope="col" data-num="true">p95</th>
              <th scope="col" data-num="true">FPS</th>
              <th scope="col" data-num="true">Runs</th>
              <th scope="col">Recorded</th>
            </tr>
          </thead>
          <tbody>
            {models.map((entry) => {
              const record = latestFor(records, entry.meta.sha256);
              if (!record) {
                return (
                  <tr key={entry.artifact} data-empty="true">
                    <th scope="row">{entry.artifact}</th>
                    <td colSpan={6} className="ek-notmeasured">
                      {twin ? "No run recorded on this machine yet." : "No run recorded on a device yet."}
                    </td>
                  </tr>
                );
              }
              return (
                <tr key={entry.artifact}>
                  <th scope="row">{entry.artifact}</th>
                  <td data-label={where}>
                    {twin
                      ? `${record.runtime} ${record.runtime_version}, ${record.provider}`
                      : `${record.device}, ${record.runtime} ${record.runtime_version}, ${record.provider}`}
                  </td>
                  <td data-num="true" data-label="Median"><Measured value={formatMs(record.latency.median_ms)} unit="ms" /></td>
                  <td data-num="true" data-label="p95"><Measured value={formatMs(record.latency.p95_ms)} unit="ms" /></td>
                  <td data-num="true" data-label="FPS"><Measured value={formatFixed(record.throughput, 1)} /></td>
                  <td data-num="true" data-label="Runs">{`${record.measured_iterations} (+${record.warmup_iterations} warm-up)`}</td>
                  <td data-label="Recorded">{date(record.recorded_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

export function Sections({ models, benchmarks, loadError, summary, onRunBenchmark, benchmarking, canBenchmark }: SectionsProps) {
  const entries = models?.models ?? [];
  const active = entries.find((entry) => entry.artifact === models?.active) ?? null;
  const runtime = models?.runtime ?? null;

  return (
    <div className="pv-sections">
      {loadError && (
        <Notice tone="error">
          <strong>The twin backend returned an error.</strong> {loadError}
        </Notice>
      )}

      <section className="pv-section" aria-labelledby="variants-title">
        <SectionTitle id="variants-title">Variants</SectionTitle>
        <p className="pv-section__lead">
          One checkpoint, exported at each precision. Accuracy is scored on the same frozen 500-image COCO split for every
          variant, so the trade-off against size is like for like.
        </p>
        <div className="ek-card pv-panel">
          <div className="ek-table-wrap">
            <table className="ek-table" data-stack="true">
              <thead>
                <tr>
                  <th scope="col">Variant</th>
                  <th scope="col">Precision</th>
                  <th scope="col">Input</th>
                  <th scope="col" data-num="true">File size</th>
                  <th scope="col" data-num="true">mAP50</th>
                  <th scope="col" data-num="true">mAP50-95</th>
                </tr>
              </thead>
              <tbody>
                {entries.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      No exported models yet. Run <span className="ek-mono">foundation/scripts/export_models.sh</span>.
                    </td>
                  </tr>
                )}
                {entries.map((entry) => (
                  <tr key={entry.artifact} aria-current={entry.artifact === models?.active ? "true" : undefined}>
                    <th scope="row">
                      {entry.artifact}
                      {entry.artifact === models?.active ? " (running)" : ""}
                    </th>
                    <td data-label="Precision">{entry.meta.precision.toUpperCase()}</td>
                    <td data-label="Input">{entry.meta.input_shape.join(" x ")} {entry.meta.input_dtype}</td>
                    <td data-num="true" data-label="File size"><Measured value={formatBytes(entry.meta.size_bytes)} /></td>
                    <td data-num="true" data-label="mAP50"><Measured value={formatFixed(entry.accuracy?.metrics["mAP50"], 3)} /></td>
                    <td data-num="true" data-label="mAP50-95"><Measured value={formatFixed(entry.accuracy?.metrics["mAP50-95"], 3)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="pv-section" aria-labelledby="latency-title">
        <SectionTitle id="latency-title">Latency records</SectionTitle>
        <p className="pv-section__lead">
          Twin and device never share a table. The first panel is this machine; the second is filled only by runs
          recorded on the phone itself.
        </p>
        <div className="pv-stack">
          <div className="ek-card pv-panel">
            <div className="pv-panel__head">
              <SectionTitle as="h3" size="md">Desktop twin</SectionTitle>
              <Button onClick={onRunBenchmark} disabled={!canBenchmark || benchmarking} busy={benchmarking}>
                {benchmarking ? "Benchmark running" : "Run twin benchmark"}
              </Button>
            </div>
            <VariantRows models={entries} records={benchmarks?.twin ?? []} twin />
          </div>
          <div className="ek-card pv-panel pv-dark">
            <div className="pv-panel__head">
              <SectionTitle as="h3" size="md" tone="dark">Device record</SectionTitle>
            </div>
            <VariantRows models={entries} records={benchmarks?.device ?? []} twin={false} />
          </div>
        </div>
      </section>

      <section className="pv-section" aria-labelledby="model-title">
        <SectionTitle id="model-title">Model</SectionTitle>
        <div className="pv-two">
          <div className="ek-card pv-panel">
            {active ? (
              <dl className="ek-facts">
                <dt>Name</dt>
                <dd>{active.meta.model_name}</dd>
                <dt>Version</dt>
                <dd className="ek-mono">{active.meta.model_version}</dd>
                <dt>Artifact</dt>
                <dd className="ek-mono">{active.artifact}</dd>
                <dt>Precision</dt>
                <dd>{active.meta.precision.toUpperCase()}</dd>
                <dt>Input</dt>
                <dd>{active.meta.input_shape.join(" x ")}, {active.meta.layout}, {active.meta.input_dtype}</dd>
                <dt>File size</dt>
                <dd>{formatBytes(active.meta.size_bytes)}</dd>
                <dt>SHA-256</dt>
                <dd className="ek-mono">{active.meta.sha256}</dd>
                <dt>Classes</dt>
                <dd>{active.meta.class_names.length}</dd>
                <dt>Licence</dt>
                <dd>{active.meta.license}</dd>
              </dl>
            ) : (
              <p className="ek-notmeasured">No model is loaded.</p>
            )}
          </div>
          <div className="ek-card pv-panel">
            {runtime && active ? (
              <dl className="ek-facts">
                <dt>Runtime</dt>
                <dd>{runtime.runtime} {runtime.runtime_version}</dd>
                <dt>Delegate</dt>
                <dd>{runtime.provider}</dd>
                <dt>Threads</dt>
                <dd>{runtime.threads ?? "runtime default"}</dd>
                <dt>Host</dt>
                <dd>{runtime.device}</dd>
                <dt>Exported with</dt>
                <dd>
                  {Object.entries(active.meta.exporter)
                    .map(([name, version]) => `${name} ${version}`)
                    .join(", ")}
                </dd>
                {active.meta.calibration && (
                  <>
                    <dt>Calibration</dt>
                    <dd>{String(active.meta.calibration["dataset"] ?? "")}</dd>
                  </>
                )}
              </dl>
            ) : (
              <p className="ek-notmeasured">Runtime details appear once a model is loaded.</p>
            )}
          </div>
        </div>
      </section>

      <section className="pv-section" aria-labelledby="session-title">
        <SectionTitle id="session-title">Session</SectionTitle>
        <div className="ek-card pv-panel">
          <dl className="ek-facts">
            <dt>Frames processed</dt>
            <dd>{summary.frames}</dd>
            <dt>Elapsed</dt>
            <dd>{summary.frames ? `${summary.elapsedS.toFixed(0)} s` : "no frames yet"}</dd>
            <dt>Inference, median</dt>
            <dd>
              <Measured
                value={formatMs(summary.inferenceMedianMs)}
                unit={`ms over ${summary.samples} ${summary.samples === 1 ? "frame" : "frames"} (this session, twin)`}
              />
            </dd>
            <dt>Inference, p95</dt>
            <dd>
              {summary.inferenceP95Ms == null ? (
                <span className="ek-notmeasured">
                  not yet measured{summary.samples > 0 ? ` (needs ${P95_MIN_FRAMES} frames, has ${summary.samples})` : ""}
                </span>
              ) : (
                <Measured value={formatMs(summary.inferenceP95Ms)} unit={`ms over ${summary.samples} frames (this session, twin)`} />
              )}
            </dd>
            <dt>Peak count per class</dt>
            <dd>{summary.peak.length ? summary.peak.map(([name, count]) => `${count} ${name}`).join(", ") : "nothing counted yet"}</dd>
            <dt>Twin transport</dt>
            <dd><Measured value={formatMs(summary.transportMs)} unit="ms browser to container, last frame" /></dd>
            <dt>Model version</dt>
            <dd className="ek-mono">{summary.modelVersion ?? "none loaded"}</dd>
          </dl>
        </div>
      </section>

      <section className="pv-section" aria-labelledby="method-title">
        <SectionTitle id="method-title">How this is measured</SectionTitle>
        <div className="pv-prose">
          <p>
            <strong>Capture</strong> is the browser grabbing the frame and encoding it, plus the backend decoding it.{" "}
            <strong>Letterbox</strong> is resizing and padding to the model input and building the tensor.{" "}
            <strong>Inference</strong> is the LiteRT interpreter call alone. <strong>Decode</strong> turns the output tensor
            into boxes in frame pixels. <strong>Overlay</strong> is the time from the answer arriving to the boxes being
            painted.
          </p>
          <p>
            The strip shows the last frame. The twin sends frames from the browser to a container, which the phone does not
            do; that hop is reported separately under Session and is not part of the pipeline.
          </p>
          <p>
            This page runs the same <span className="ek-mono">.tflite</span> files the Android app loads, on a development
            machine. Its numbers describe this machine. Device numbers come only from benchmark records written by the app
            on the phone, and read "not yet measured" until such a record exists.
          </p>
        </div>
      </section>
    </div>
  );
}
