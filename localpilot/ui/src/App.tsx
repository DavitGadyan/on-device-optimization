import { useEffect, useRef, useState } from "react";
import { AppBar, Button, Notice, PipelineStrip, SectionTitle, StatusPill, formatMs, type Tone } from "@edge/ui-kit";
import { api, type Done, type ModelInfo, type Source } from "./api";
import { Sections } from "./Sections";

interface Turn { id: number; q: string; a: string; sources: Source[]; done?: Done; error?: string }

const SUGGESTIONS = ["What does fault F12 on the conveyor mean?", "How often do I replace the compressor oil separator?", "When should I top up battery electrolyte?", "What is the warranty on the CV-200?"];

function Answer({ text, cited, onCite }: { text: string; cited: number[]; onCite: (n: number) => void }) {
  const parts = text.split(/(\[\d+\])/g);
  return <p className="lp-answer">{parts.map((p, i) => {
    const m = /^\[(\d+)\]$/.exec(p);
    return m ? <button key={i} type="button" className="lp-cite" data-valid={cited.includes(Number(m[1]))} onClick={() => onCite(Number(m[1]))}>{m[1]}</button> : <span key={i}>{p}</span>;
  })}</p>;
}

export function App() {
  const [info, setInfo] = useState<ModelInfo | null>(null);
  const [status, setStatus] = useState<"loading" | "ok" | "offline">("loading");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [focus, setFocus] = useState<number | null>(null);
  const [rec, setRec] = useState<MediaRecorder | null>(null);
  const [micErr, setMicErr] = useState<string | null>(null);
  const idRef = useRef(0);

  useEffect(() => {
    const poll = () => api.health().then((h) => { setStatus(h.status === "ok" ? "ok" : "loading"); if (h.status === "ok" && !info) api.model().then(setInfo).catch(() => {}); }).catch(() => setStatus("offline"));
    poll();
    const t = setInterval(poll, 4000);
    return () => clearInterval(t);
  }, [info]);

  const ask = async (question: string) => {
    if (!question.trim() || busy) return;
    const id = ++idRef.current;
    setBusy(true); setQ(""); setFocus(null);
    setTurns((t) => [...t.slice(-4), { id, q: question, a: "", sources: [] }]);
    const upd = (f: (t: Turn) => Turn) => setTurns((all) => all.map((t) => (t.id === id ? f(t) : t)));
    try {
      await api.chat(question, { sources: (s) => upd((t) => ({ ...t, sources: s })), token: (tok) => upd((t) => ({ ...t, a: t.a + tok })), done: (d) => upd((t) => ({ ...t, a: d.text, done: d })) });
    } catch (e) { upd((t) => ({ ...t, error: e instanceof Error ? e.message : String(e) })); }
    finally { setBusy(false); }
  };

  const toggleMic = async () => {
    if (rec) { rec.stop(); return; }
    setMicErr(null);
    let stream: MediaStream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { setMicErr("Microphone access was refused or no microphone is connected."); return; }
    const r = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    r.ondataavailable = (e) => chunks.push(e.data);
    r.onstop = async () => { stream.getTracks().forEach((t) => t.stop()); setRec(null); try { const res = await api.transcribe(new Blob(chunks, { type: r.mimeType })); setQ(res.text); } catch { setMicErr("Transcription failed; type the question instead."); } };
    r.start(); setRec(r);
  };

  const last = turns[turns.length - 1];
  const snippet = (t: string) => { const c = t.replace(/^#+\s*/gm, "").replace(/\s*#+\s+/g, " ").replace(/\s+/g, " ").trim(); return c.length > 130 ? `${c.slice(0, 130)}…` : c; };
  const m = last?.done?.metrics;
  const tone: Tone = status === "offline" ? "error" : busy ? "live" : status === "ok" ? "live" : "idle";
  const pill = status === "offline" ? "Local · API offline" : status === "loading" ? "Local · loading model" : busy ? "Local · generating" : "Local · ready";
  const identity = info ? ["qwen2.5-1.5b-instruct", "llama.cpp", "Q4_K_M", `${info.llm.context} ctx`] : [];

  return (
    <>
      <AppBar name="LocalPilot" identity={identity} end={<StatusPill label={pill} tone={tone} title={`LocalPilot: ${pill}`} />} />
      <main>
        <div className="lp-stage">
          <div className="lp-chatcol">
          <section className="lp-chat" aria-labelledby="chat-title">
            <SectionTitle id="chat-title" size="md" tone="dark">Ask the manuals</SectionTitle>
            {status === "offline" && <Notice tone="error"><strong>The local assistant is not running.</strong> Start it with <code>foundation/scripts/dc --profile localpilot up -d</code>.</Notice>}
            {micErr && <Notice tone="error">{micErr}</Notice>}
            {turns.length === 0 && status !== "offline" && (
              <div className="lp-empty">
                <p>Answers come only from the documents on this machine, with the page they came from. If the documents do not say, LocalPilot says so.</p>
                <div className="lp-suggest">{SUGGESTIONS.map((s) => <button key={s} type="button" onClick={() => void ask(s)} disabled={status !== "ok"}>{s}</button>)}</div>
              </div>
            )}
            <ol className="lp-turns" aria-busy={busy}>
              {turns.map((t) => (
                <li key={t.id}>
                  <p className="lp-q">{t.q}</p>
                  {t.error ? <p className="lp-err"><span className="ek-dot" data-tone="error" aria-hidden="true" />{t.error}</p> : <Answer text={t.a || "…"} cited={t.done?.cited ?? []} onCite={setFocus} />}
                  {t.done && (
                    <p className="lp-meta" data-abstained={t.done.abstained}>
                      <span className="ek-dot" data-tone={t.done.abstained ? "warn" : "live"} aria-hidden="true" />
                      {t.done.abstained ? `Not in the local documents${t.done.reason ? ` (${t.done.reason})` : ""}.` : t.done.cited.length ? `Cites ${t.done.cited.map((n) => { const s = t.sources[n - 1]; return s ? `${s.title.split(",")[0]}, p. ${s.page}` : ""; }).join("; ")}.` : t.done.reason}
                    </p>
                  )}
                </li>
              ))}
            </ol>
            <p className="lp-visually-hidden" role="status" aria-live="polite">{last?.done ? `${last.done.abstained ? "Not in the local documents." : last.done.text}` : ""}</p>
            <form className="lp-ask" onSubmit={(e) => { e.preventDefault(); void ask(q); }}>
              <label className="lp-visually-hidden" htmlFor="q">Question</label>
              <input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about the conveyor, the charger or the compressor" disabled={status !== "ok"} autoComplete="off" />
              <Button tone="dark" onClick={() => void toggleMic()} disabled={status !== "ok"} pressed={!!rec}>{rec ? "Stop" : "Speak"}</Button>
              <Button tone="dark" type="submit" disabled={status !== "ok" || busy || !q.trim()} busy={busy}>Ask</Button>
            </form>
          </section>

          <div className="lp-strip">
            <p className="lp-muted">{m ? `Last answer: ${m.prompt_tokens} prompt tokens, ${m.completion_tokens} generated${m.gen_tps ? `, ${m.gen_tps.toFixed(1)} tokens/s` : ""}${m.peak_rss_mb ? `, ${Math.round(m.peak_rss_mb)} MB resident` : ""}. Measured on this machine.` : "Timings of the last answer, measured on this machine."}</p>
            <PipelineStrip emphasis="generate" emptyText="waiting for a question" stages={[
              { key: "retrieve", label: "Retrieve", ms: m?.retrieve_ms ?? null },
              { key: "prompt", label: "First token", ms: m && m.completion_tokens > 0 ? m.ttft_ms : null },
              { key: "generate", label: "Generate", ms: m && m.completion_tokens > 0 ? m.generate_ms : null },
              { key: "total", label: "Total", ms: m ? (m.retrieve_ms ?? 0) + m.total_ms : null },
            ]} />
            {m && m.completion_tokens === 0 && <p className="lp-muted">The model was not called: retrieval found no page close enough ({formatMs(m.retrieve_ms)} ms to decide).</p>}
          </div>
          </div>

          <aside className="ek-card lp-sources" aria-labelledby="src-title">
            <SectionTitle id="src-title" size="md">Sources</SectionTitle>
            {!last && <p className="lp-muted">The pages retrieved for each question appear here.</p>}
            <ol>
              {last?.sources.map((s) => (
                <li key={s.n} data-cited={last.done?.cited.includes(s.n)} data-focus={focus === s.n}>
                  <div className="lp-src-head"><span className="lp-src-n">{s.n}</span><strong>{s.title.split(",")[0]}</strong><span>p. {s.page}</span><span className="lp-score">{s.score.toFixed(2)}</span></div>
                  <p>{snippet(s.text)}</p>
                </li>
              ))}
            </ol>
          </aside>
        </div>


        <Sections info={info} ready={status === "ok"} />
      </main>
    </>
  );
}
