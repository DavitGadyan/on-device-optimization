import { useEffect, useState } from "react";
import { Button, Measured, Notice, SectionTitle, formatBytes, formatMs } from "@edge/ui-kit";
import { api, type Evaluation, type ModelInfo, type WorkOrder } from "./api";

const pct = (v: number | null | undefined) => (v == null ? null : `${(v * 100).toFixed(0)} %`);

export function Sections({ info, ready }: { info: ModelInfo | null; ready: boolean }) {
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  useEffect(() => { api.benchmarks().then((b) => setEvaluation(b.evaluation)).catch(() => {}); }, []);
  return (
    <div className="lp-sections">
      <WorkOrders ready={ready} />
      <ShiftSummary ready={ready} />
      <section aria-labelledby="eval-title">
        <SectionTitle id="eval-title">Measured on a fixed question set</SectionTitle>
        <p className="lp-lead">{evaluation ? `${evaluation.questions} questions with a known answer page, plus ${evaluation.unanswerable} the documents cannot answer. Run on this machine.` : "A fixed set of questions with known answer pages, plus questions the documents cannot answer."}</p>
        <div className="ek-card lp-panel">
          <dl className="lp-kpis">
            <div><dt>Right page in top 4</dt><dd><Measured value={pct(evaluation?.retrieval_recall_at_4)} /></dd></div>
            <div><dt>Answer correct</dt><dd><Measured value={pct(evaluation?.answer_accuracy)} /></dd></div>
            <div><dt>Cites the right page</dt><dd><Measured value={pct(evaluation?.citation_accuracy)} /></dd></div>
            <div><dt>Says "not found" when it should</dt><dd><Measured value={pct(evaluation?.abstain_accuracy)} /></dd></div>
            <div><dt>First token, median</dt><dd><Measured value={formatMs(evaluation?.ttft_ms_median)} unit="ms" /></dd></div>
            <div><dt>Generation, median</dt><dd><Measured value={evaluation?.gen_tps_median?.toFixed(1)} unit="tokens/s" /></dd></div>
          </dl>
        </div>
      </section>
      <section aria-labelledby="model-title">
        <SectionTitle id="model-title">What runs here</SectionTitle>
        <div className="lp-two">
          <div className="ek-card lp-panel">
            <dl className="ek-facts">
              <dt>Language model</dt><dd>{info ? `${info.llm.name}, ${info.llm.quantization}` : "loading"}</dd>
              <dt>Source</dt><dd className="ek-mono">{info?.llm.source ?? "not recorded"}</dd>
              <dt>File</dt><dd><Measured value={info?.llm.size_bytes ? formatBytes(info.llm.size_bytes) : null} /></dd>
              <dt>SHA-256</dt><dd className="ek-mono">{info?.llm.sha256 ?? "not recorded"}</dd>
              <dt>Runtime</dt><dd>{info ? `${info.llm.runtime}, ${info.llm.threads} threads, ${info.llm.context} token context` : "loading"}</dd>
              <dt>Load time</dt><dd><Measured value={formatMs(info?.llm.load_ms)} unit="ms" /></dd>
              <dt>Licence</dt><dd>{info?.llm.license ?? "not recorded"}</dd>
            </dl>
          </div>
          <div className="ek-card lp-panel">
            <dl className="ek-facts">
              <dt>Embeddings</dt><dd>{info ? `${info.embeddings.name}, ${info.embeddings.runtime}, ${info.embeddings.dim} dimensions` : "loading"}</dd>
              <dt>Speech</dt><dd>{info ? `${info.speech.name}, ${info.speech.runtime}` : "loading"}</dd>
              <dt>Index</dt><dd>{info ? `${info.index.chunks} pages from ${info.index.documents.length} documents, SQLite on this machine` : "loading"}</dd>
              <dt>Documents</dt><dd>{info?.index.documents.map(([, title, kind]) => `${title.split(",")[0]} (${kind})`).join("; ") ?? "loading"}</dd>
              <dt>Network</dt><dd>Not used. The models were downloaded once; the service runs with the network off.</dd>
            </dl>
          </div>
        </div>
      </section>
      <section aria-labelledby="how-title">
        <SectionTitle id="how-title">How answers are kept honest</SectionTitle>
        <div className="lp-prose">
          <p>Each question is embedded and compared with every page of the local documents. If no page is close enough, LocalPilot answers "not found" without asking the language model, so it has nothing to invent from.</p>
          <p>Otherwise the closest pages are given to the model with numbered labels, and it must cite them. Citations that do not point to a retrieved page are not shown as valid.</p>
          <p>Anything that changes a record, such as a work order, is only proposed by the model. It is written after a person confirms it.</p>
        </div>
      </section>
    </div>
  );
}

function WorkOrders({ ready }: { ready: boolean }) {
  const [note, setNote] = useState("The conveyor belt keeps slipping on line 2 and the drive shows F12. Probably needs tension check, urgent.");
  const [proposal, setProposal] = useState<{ id: string; order: WorkOrder; ms: number } | null>(null);
  const [saved, setSaved] = useState<(WorkOrder & { id: string })[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (ready) api.workOrders().then(setSaved).catch(() => {}); }, [ready]);
  const propose = async () => {
    setBusy(true); setErr(null);
    try { const r = await api.workOrder(note); setProposal({ id: r.proposal_id, order: r.work_order, ms: r.metrics.total_ms }); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  return (
    <section aria-labelledby="wo-title">
      <SectionTitle id="wo-title">Note to work order</SectionTitle>
      <p className="lp-lead">The model turns a technician's note into a structured work order. A grammar forces valid fields; nothing is saved until you confirm.</p>
      <div className="lp-two">
        <div className="ek-card lp-panel">
          <label className="lp-field" htmlFor="note">Technician's note</label>
          <textarea id="note" value={note} onChange={(e) => setNote(e.target.value)} rows={4} />
          <Button onClick={() => void propose()} disabled={!ready || busy || note.trim().length < 5} busy={busy}>Draft work order</Button>
          {err && <Notice tone="error">{err}</Notice>}
        </div>
        <div className="ek-card lp-panel">
          {!proposal && <p className="lp-muted">The draft appears here for review.</p>}
          {proposal && (
            <>
              <dl className="ek-facts">
                <dt>Asset</dt><dd>{proposal.order.asset}</dd>
                <dt>Problem</dt><dd>{proposal.order.problem}</dd>
                <dt>Action</dt><dd>{proposal.order.action}</dd>
                <dt>Priority</dt><dd>{proposal.order.priority}</dd>
                <dt>Parts</dt><dd>{proposal.order.parts.length ? proposal.order.parts.join(", ") : "none named"}</dd>
                <dt>Drafted in</dt><dd>{formatMs(proposal.ms)} ms</dd>
              </dl>
              <div className="lp-row">
                <Button className="lp-primary" onClick={async () => { try { const r = await api.confirm(proposal.id); setSaved((s) => [r, ...s]); setProposal(null); } catch (e) { setErr(e instanceof Error ? e.message : "Could not save; the proposal may have expired."); } }}>Confirm and save</Button>
                <Button onClick={async () => { try { await api.cancel(proposal.id); } catch { /* already gone: nothing to discard */ } setProposal(null); }}>Discard</Button>
              </div>
            </>
          )}
          {saved.length > 0 && <p className="lp-muted lp-saved">Saved: {saved.slice(0, 3).map((s) => `${s.id} (${s.asset})`).join(", ")}</p>}
        </div>
      </div>
    </section>
  );
}

function ShiftSummary({ ready }: { ready: boolean }) {
  const [out, setOut] = useState<{ events: number; summary: string; ms: number } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <section aria-labelledby="sum-title">
      <SectionTitle id="sum-title">Shift summary</SectionTitle>
      <p className="lp-lead">Summarises the latest SentinelEdge events from the site's local event store.</p>
      <div className="ek-card lp-panel">
        <Button disabled={!ready || busy} busy={busy} onClick={async () => { setBusy(true); setErr(null); try { const r = await api.summarize("sentineledge"); setOut({ events: r.events, summary: r.summary, ms: r.metrics.total_ms }); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } }}>Summarise SentinelEdge events</Button>
        {err && <Notice tone="error">{err}</Notice>}
        {out && <div className="lp-summary"><p className="lp-muted">{out.events} events, written in {formatMs(out.ms)} ms</p><p>{out.summary}</p></div>}
      </div>
    </section>
  );
}
