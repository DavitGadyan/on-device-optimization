import { useEffect, useMemo, useRef, useState } from "react";
import { AppBar, Button, Notice, PipelineStrip, SectionTitle, StatusPill, formatMs, type Tone } from "@edge/ui-kit";
import { api, type Diagnostics, type StreamMsg } from "./api";
import { useMic } from "./useMic";
import { Sections } from "./Sections";

interface Line { id: number; text: string; at: string; confidence?: number; decision?: StreamMsg }

const DECISION_LABEL: Record<string, string> = {
  run: "Ran", confirm: "Waiting for yes", clarify: "Did you mean", ignored: "No action", cancelled: "Cancelled", nothing_pending: "No action",
};

export function App() {
  const [diag, setDiag] = useState<Diagnostics | null>(null);
  const [offline, setOffline] = useState(false);
  const [lines, setLines] = useState<Line[]>([]);
  const [partial, setPartial] = useState<string>("");
  const [speaking, setSpeaking] = useState(false);
  const [last, setLast] = useState<StreamMsg | null>(null);
  const [decision, setDecision] = useState<StreamMsg | null>(null);
  const [state, setState] = useState<{ recording: boolean; process: string } | null>(null);
  const idRef = useRef(0);
  const chunkMs = 320;

  const refresh = () => api.diagnostics().then((d) => { setDiag(d); setOffline(false); setState((s) => s ?? d.actions); }).catch(() => setOffline(true));
  useEffect(() => { refresh(); const t = setInterval(refresh, 5000); return () => clearInterval(t); }, []);

  const mic = useMic(chunkMs, (m) => {
    if (m.kind === "speech_start") { setSpeaking(true); setPartial(""); }
    if (m.kind === "partial") setPartial(m.text ?? "");
    if (m.kind === "final") {
      setSpeaking(false); setPartial(""); setLast(m);
      if (m.text) setLines((ls) => [...ls.slice(-7), { id: ++idRef.current, text: m.text!, at: new Date().toLocaleTimeString(), confidence: m.confidence }]);
    }
    if (m.kind === "decision") {
      setDecision(m);
      if (m.state) setState(m.state);
      setLines((ls) => ls.length ? [...ls.slice(0, -1), { ...ls[ls.length - 1]!, decision: m }] : ls);
    }
  });

  const tone: Tone = offline ? "error" : mic.state.kind === "on" ? "live" : "idle";
  const pill = offline ? "Twin · backend offline" : mic.state.kind === "on" ? (speaking ? "Twin · hearing speech" : "Twin · listening") : "Twin · microphone off";
  const identity = diag ? ["whisper-tiny.en", "ONNX Runtime", diag.precision ?? "", "16 kHz"] : [];
  const t = last?.timings_ms;
  const stages = useMemo(() => [
    { key: "features", label: "Features", ms: t?.features ?? null },
    { key: "encoder", label: "Encoder", ms: t?.encoder ?? null },
    { key: "decoder", label: "Decoder", ms: t?.decoder ?? null },
    { key: "intent", label: "Intent", ms: decision?.intent_ms ?? null },
  ], [last, decision, diag, t]);

  return (
    <>
      <AppBar name="EdgeVoice" identity={identity} end={<StatusPill label={pill} tone={tone} title={`EdgeVoice: ${pill}`} />} />
      <main>
        <div className="ev-stage">
          <section className="ev-transcript" aria-labelledby="tr-title">
            <div className="ev-transcript__head">
              <SectionTitle id="tr-title" size="md" tone="dark">Transcript</SectionTitle>
              <div className="ev-meter" aria-hidden="true"><span style={{ transform: `scaleX(${Math.min(1, mic.level * 2.5)})` }} /></div>
            </div>
            {lines.length === 0 && !partial && (
              <p className="ev-empty">{mic.state.kind === "on" ? "Listening. Say a command such as “start recording” or “show the last inspection”." : "Start the microphone and speak. Audio stays on this machine; nothing goes to a cloud service."}</p>
            )}
            <ol className="ev-lines" aria-live="polite" aria-relevant="additions">
              {lines.map((l) => (
                <li key={l.id}>
                  <p className="ev-said">{l.text}</p>
                  <p className="ev-meta">{l.at}{l.confidence != null ? ` · confidence ${l.confidence.toFixed(2)}` : ""}</p>
                  {l.decision && (
                    <p className="ev-decision" data-kind={l.decision.decision}>
                      <span className="ek-dot" data-tone={l.decision.decision === "run" ? "live" : l.decision.decision === "confirm" || l.decision.decision === "clarify" ? "warn" : "idle"} aria-hidden="true" />
                      <strong>{DECISION_LABEL[l.decision.decision ?? ""] ?? ""}{l.decision.intent ? `: ${l.decision.intent}` : ""}</strong>
                      <span>{l.decision.action ?? l.decision.message}</span>
                    </p>
                  )}
                </li>
              ))}
              {partial && <li className="ev-partial" aria-hidden="true"><p className="ev-said">{partial}</p><p className="ev-meta">partial, still listening</p></li>}
            </ol>
            <div className="ev-controls">
              {mic.state.kind === "on"
                ? <Button tone="dark" onClick={mic.stop}>Stop microphone</Button>
                : <Button tone="dark" onClick={() => void mic.start()} disabled={offline} busy={mic.state.kind === "starting"}>Start microphone</Button>}
              {mic.state.kind === "denied" && <span className="ev-warn"><span className="ek-dot" data-tone="error" aria-hidden="true" />Microphone permission was refused. Allow it in the browser's site settings.</span>}
              {mic.state.kind === "error" && <span className="ev-warn"><span className="ek-dot" data-tone="error" aria-hidden="true" />{mic.state.message}</span>}
            </div>
          </section>

          <aside className="ev-side">
            <section className="ek-card ev-card" aria-labelledby="cmd-title">
              <SectionTitle id="cmd-title" size="md">Commands</SectionTitle>
              {diag ? (
                <ul className="ev-cmds">
                  {diag.commands.map((c) => {
                    const active = decision?.intent === c.label;
                    return (
                      <li key={c.name} data-active={active}>
                        <span>{c.label}</span><small>{active ? "last heard" : c.confirm ? "asks for yes" : ""}</small>
                      </li>
                    );
                  })}
                </ul>
              ) : <p className="ev-muted ev-pad">{offline ? "Not available: the local backend is not answering." : "Loading the command list."}</p>}
            </section>
            <section className="ek-card ev-card" aria-labelledby="state-title">
              <SectionTitle id="state-title" size="md">Machine</SectionTitle>
              <dl className="ev-state">
                <div><dt>Recording</dt>{state ? <dd data-on={state.recording}><span className="ek-dot" data-tone={state.recording ? "live" : "idle"} aria-hidden="true" />{state.recording ? "On" : "Off"}</dd> : <dd className="ek-notmeasured">not yet known</dd>}</div>
                <div><dt>Process</dt>{state && (state.process === "running" || state.process === "stopped") ? <dd data-on={state.process === "running"}><span className="ek-dot" data-tone={state.process === "running" ? "live" : "error"} aria-hidden="true" />{state.process === "running" ? "Running" : "Stopped"}</dd> : <dd className="ek-notmeasured">not yet known</dd>}</div>
              </dl>
            </section>
          </aside>
        </div>

        <div className="ev-strip">
          <p className="ev-muted">Last utterance{last?.audio_end_s != null && last.audio_start_s != null ? `, ${(last.audio_end_s - last.audio_start_s).toFixed(1)} s of speech` : ""}{last?.compute_ms != null ? `; transcription took ${formatMs(last.compute_ms)} ms after the utterance ended` : ""}{last?.rtf != null ? `; real-time factor ${last.rtf.toFixed(2)}${last.rtf > 1 ? ", slower than real time on this machine" : ""}` : ""}.{diag?.settings.vad ? ` Setting, not a measurement: the VAD waits ${diag.settings.min_silence_ms} ms of silence before it ends an utterance.` : ""}</p>
          <PipelineStrip emphasis="encoder" emptyText="waiting for speech" stages={stages} />
        </div>

        {offline && <div className="ev-strip"><Notice tone="error"><strong>The local backend is not answering.</strong> The tables below stay empty until it is back; that is not a result.</Notice></div>}
        <Sections diag={diag} offline={offline} onSettings={async (s) => { await api.settings(s); await refresh(); }} />
      </main>
    </>
  );
}
