import { useEffect, useState } from "react";
import { Button, Measured, SectionTitle, formatBytes, formatFixed, formatMs, type BenchmarkRecord } from "@edge/ui-kit";
import { api, type Diagnostics, type Evaluation, type Settings } from "./api";

const pct = (v: number | null | undefined) => (v == null ? null : `${(v * 100).toFixed(1)} %`);
const STREAM_LABEL: Record<string, string> = {
  chunk160ms_vadon: "160 ms chunks, VAD on", chunk320ms_vadon: "320 ms chunks, VAD on", chunk640ms_vadon: "640 ms chunks, VAD on", chunk320ms_vadoff: "320 ms chunks, VAD off",
};

export function Sections({ diag, offline, onSettings }: { diag: Diagnostics | null; offline: boolean; onSettings: (s: Settings) => Promise<void> }) {
  const [bench, setBench] = useState<{ twin: BenchmarkRecord[]; device: BenchmarkRecord[]; evaluation: Evaluation | null } | null>(null);
  const [benchFailed, setBenchFailed] = useState(false);
  useEffect(() => { api.benchmarks().then(setBench).catch(() => { setBenchFailed(true); setBench({ twin: [], device: [], evaluation: null }); }); }, []);
  const ev = bench?.evaluation;
  const precisions = ev ? Object.keys(ev.results) : [];

  return (
    <div className="ev-sections">
      <section aria-labelledby="acc-title">
        <SectionTitle id="acc-title">Accuracy and speed</SectionTitle>
        <p className="ev-lead">{ev ? `Word error rate on ${ev.utterances} LibriSpeech test-clean utterances (${Math.round(ev.audio_s / 60)} min), the same set for every variant, measured on this machine with ${ev.threads} threads.` : "Word error rate on a frozen LibriSpeech test-clean set, measured on this machine."}</p>
        <div className="ek-card ev-panel">
          <div className="ek-table-wrap">
            <table className="ek-table" data-stack="true">
              <thead><tr><th scope="col">Model</th><th scope="col" data-num="true">Size</th><th scope="col" data-num="true">WER quiet</th><th scope="col" data-num="true">WER white noise 10 dB</th><th scope="col" data-num="true">WER babble 5 dB</th><th scope="col" data-num="true">Real-time factor</th><th scope="col" data-num="true">Command accuracy</th></tr></thead>
              <tbody>
                {!diag && <tr><td colSpan={7} className="ek-notmeasured">{offline ? "Could not read the models (backend not answering)." : "Loading."}</td></tr>}
                {(diag?.models ?? []).map((m) => {
                  const r = ev?.results[m.precision];
                  const size = (m.encoder?.size_bytes ?? 0) + (m.decoder?.size_bytes ?? 0);
                  return (
                    <tr key={m.precision}>
                      <th scope="row">whisper-tiny.en {m.precision.toUpperCase()}{diag?.precision === m.precision ? " (running)" : ""}</th>
                      <td data-num="true" data-label="Size"><Measured value={size ? formatBytes(size) : null} /></td>
                      <td data-num="true" data-label="WER quiet"><Measured value={pct(r?.clean.wer)} /></td>
                      <td data-num="true" data-label="WER white noise 10 dB"><Measured value={pct(r?.white_10db.wer)} /></td>
                      <td data-num="true" data-label="WER babble 5 dB"><Measured value={pct(r?.babble_5db.wer)} /></td>
                      <td data-num="true" data-label="Real-time factor"><Measured value={formatFixed(r?.clean.rtf_median, 3)} /></td>
                      <td data-num="true" data-label="Command accuracy"><Measured value={r ? `${pct(r.commands.intent_accuracy)} of ${r.commands.commands}` : null} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="ev-muted ev-note">Real-time factor is compute time divided by audio time: below 1 is faster than real time. Command accuracy uses {ev ? Object.values(ev.results)[0]?.commands.voices.length : 4} synthetic voices saying the command set; on other speech, the right outcome is no action.</p>
        </div>
      </section>

      <section aria-labelledby="stream-title">
        <SectionTitle id="stream-title">Streaming</SectionTitle>
        <p className="ev-lead">Audio fed in chunks as a microphone delivers it. "First partial" and "final" are the compute time after the audio that triggers them arrives; the final also waits for the end-of-speech silence.</p>
        <div className="ek-card ev-panel">
          <div className="ek-table-wrap">
            <table className="ek-table" data-stack="true">
              <thead><tr><th scope="col">Setting</th><th scope="col">Model</th><th scope="col" data-num="true">WER</th><th scope="col" data-num="true">First partial</th><th scope="col" data-num="true">Final, median</th><th scope="col" data-num="true">Final, p95</th><th scope="col" data-num="true">End wait</th><th scope="col" data-num="true">RTF</th></tr></thead>
              <tbody>
                {precisions.length === 0 && <tr><td colSpan={8} className="ek-notmeasured">{benchFailed ? "Could not read the records (backend not answering)." : "No streaming run recorded yet. Run edgevoice/benchmarks/evaluate.py."}</td></tr>}
                {precisions.flatMap((p) => Object.entries(ev!.results[p]!.streaming).map(([k, s]) => (
                  <tr key={`${p}-${k}`}>
                    <th scope="row">{STREAM_LABEL[k] ?? k}</th>
                    <td data-label="Model">{p.toUpperCase()}</td>
                    <td data-num="true" data-label="WER">{pct(s.wer)}</td>
                    <td data-num="true" data-label="First partial"><Measured value={formatMs(s.first_partial_compute_ms_median)} unit="ms" /></td>
                    <td data-num="true" data-label="Final, median"><Measured value={formatMs(s.final_compute_ms_median)} unit="ms" /></td>
                    <td data-num="true" data-label="Final, p95"><Measured value={formatMs(s.final_compute_ms_p95)} unit="ms" /></td>
                    <td data-num="true" data-label="End wait">{s.vad_end_of_utterance_hangover_ms != null ? `${s.vad_end_of_utterance_hangover_ms} ms` : "none (no VAD)"}</td>
                    <td data-num="true" data-label="RTF">{s.rtf.toFixed(3)}</td>
                  </tr>
                )))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <SettingsPanel diag={diag} onSettings={onSettings} />

      <section aria-labelledby="npu-title">
        <SectionTitle id="npu-title">Snapdragon NPU</SectionTitle>
        <p className="ev-lead">The Qualcomm path runs Whisper through the QNN execution provider on the Hexagon NPU. It is profiled on hosted Snapdragon devices through Qualcomm AI Hub and recorded here; nothing is filled in until a run exists.</p>
        <div className="ek-card ev-panel ev-dark">
          <div className="ek-table-wrap">
            <table className="ek-table" data-stack="true">
              <thead><tr><th scope="col">Device</th><th scope="col">Runtime</th><th scope="col" data-num="true">Median</th><th scope="col" data-num="true">p95</th><th scope="col">NPU coverage</th><th scope="col">Recorded</th></tr></thead>
              <tbody>
                {(bench?.device ?? []).length === 0 && <tr><th scope="row">Snapdragon (AI Hub)</th><td colSpan={5} className="ek-notmeasured">No run recorded on a Snapdragon device yet.</td></tr>}
                {(bench?.device ?? []).map((r) => (
                  <tr key={r.record_id}>
                    <th scope="row">{r.device}</th>
                    <td data-label="Runtime">{r.runtime} {r.runtime_version}, {r.provider}, {r.precision.toUpperCase()}</td>
                    <td data-num="true" data-label="Median">{formatMs(r.latency.median_ms)} ms</td>
                    <td data-num="true" data-label="p95">{formatMs(r.latency.p95_ms)} ms</td>
                    <td data-label="NPU coverage">{r.notes ?? "not reported"}</td>
                    <td data-label="Recorded">{r.recorded_at.slice(0, 16).replace("T", " ")} UTC</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section aria-labelledby="how-title">
        <SectionTitle id="how-title">How it works</SectionTitle>
        <div className="ev-prose">
          <p>The browser records the microphone at 16 kHz and sends 320 ms chunks. Silero VAD marks where speech starts and ends. While someone speaks, Whisper re-reads the utterance about once a second to show a partial transcript; when the speaker pauses, it runs once more for the final text.</p>
          <p>The final text goes to a fixed command grammar, not to a language model. A command runs only when the match is clear; "stop the process" also needs a spoken "yes" within {diag?.thresholds.confirm_window_s ?? 10} seconds. Anything else is shown and ignored.</p>
          <p>Everything runs on this machine. The same models, features and command layer run in the Android app, where ONNX Runtime can use the Snapdragon NPU.</p>
        </div>
      </section>
    </div>
  );
}

function SettingsPanel({ diag, onSettings }: { diag: Diagnostics | null; onSettings: (s: Settings) => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  if (!diag) return null;
  const s = diag.settings;
  const set = async (patch: Partial<Settings>) => { setBusy(true); try { await onSettings({ ...s, ...patch }); } finally { setBusy(false); } };
  return (
    <section aria-labelledby="diag-title">
      <SectionTitle id="diag-title">Diagnostics</SectionTitle>
      <div className="ev-two">
        <div className="ek-card ev-panel">
          <dl className="ek-facts">
            <dt>Runtime</dt><dd>{diag.runtime}, {diag.providers.join(", ") || "not loaded"}</dd>
            <dt>QNN</dt><dd>{diag.qnn}</dd>
            <dt>Precision</dt><dd>{diag.precision?.toUpperCase() ?? "loading"}</dd>
            <dt>Threads</dt><dd>{diag.threads}</dd>
            <dt>Audio</dt><dd>{diag.audio.sample_rate / 1000} kHz {diag.audio.format}, VAD frame {diag.audio.vad_frame_ms} ms, chunk 320 ms</dd>
            <dt>Thresholds</dt><dd>run at {diag.thresholds.accept}, ask at {diag.thresholds.clarify}, margin {diag.thresholds.margin}</dd>
            <dt>Host</dt><dd>{diag.device}</dd>
          </dl>
        </div>
        <div className="ek-card ev-panel">
          <p className="ev-field">Model precision</p>
          <div className="ev-seg">{(["fp32", "int8"] as const).map((p) => <Button key={p} pressed={s.precision === p} disabled={busy} onClick={() => void set({ precision: p })}>{p.toUpperCase()}</Button>)}</div>
          <p className="ev-field">Voice activity detection</p>
          <div className="ev-seg"><Button pressed={s.vad} disabled={busy} onClick={() => void set({ vad: true })}>On</Button><Button pressed={!s.vad} disabled={busy} onClick={() => void set({ vad: false })}>Off</Button></div>
          <p className="ev-muted">Changes apply to the next microphone session.</p>
        </div>
      </div>
    </section>
  );
}
