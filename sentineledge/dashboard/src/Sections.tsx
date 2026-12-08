import { useEffect, useState } from "react";
import { Button, Measured, Notice, SectionTitle, formatFixed, formatMs, type BenchmarkRecord } from "@edge/ui-kit";
import { api, EVENT_LABEL, type Camera, type EventRow, type Live, type Point, type Tripwire, type Zone } from "./api";
import { ZoneLayer, type Draft } from "./ZoneLayer";

const when = (ts: number) => new Date(ts * 1000).toISOString().slice(0, 19).replace("T", " ") + " UTC"; // same clock as the side panel
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 32) || "zone";

/** Target rows of the cross-device table. Only recorded runs fill them. */
const TARGETS = [
  { key: "twin", label: "Desktop twin", note: "This development machine, ONNX Runtime CPU in Docker", match: (r: BenchmarkRecord) => r.is_desktop_twin },
  { key: "orin-fp16", label: "Jetson Orin Nano", note: "TensorRT FP16 engine built on the device", match: (r: BenchmarkRecord) => !r.is_desktop_twin && /orin/i.test(r.device) && r.precision === "fp16" },
  { key: "orin-int8", label: "Jetson Orin Nano", note: "TensorRT INT8, calibrated on coco_calib300", match: (r: BenchmarkRecord) => !r.is_desktop_twin && /orin/i.test(r.device) && r.precision === "int8" },
  { key: "pi4", label: "Raspberry Pi 4", note: "NCNN on the Cortex-A72 CPU", match: (r: BenchmarkRecord) => !r.is_desktop_twin && /raspberry/i.test(r.device) },
];

export function Sections({ cameras, live, onSaved, offline }: { cameras: Camera[]; live: Live | null; onSaved: () => void; offline: boolean }) {
  return (
    <div className="se-sections">
      {offline && <Notice tone="error"><strong>The local API is not answering.</strong> Tables below show nothing until it is back; that is not an empty result.</Notice>}
      <EventLog cameras={cameras} />
      <ZoneEditor cameras={cameras} onSaved={onSaved} />
      <Performance cameras={cameras} live={live} />
      <CrossDevice />
      <section className="se-section" aria-labelledby="how-title">
        <SectionTitle id="how-title">How it works offline</SectionTitle>
        <div className="se-prose">
          <p>The edge agent reads each camera, runs the detector, keeps track identities, and applies the rules for this site. It runs in a container with no network interface at all, so detection and event recording do not depend on the internet.</p>
          <p>Events and their snapshots are written to a local SQLite store and kept for the retention period set for the site. This dashboard and its API read the same store. If the agent restarts, the cameras show "no signal" until it is back, and nothing is lost that was already written.</p>
          <p>A zone counts a person when their feet are inside it, not the middle of the box, because zones are drawn on the floor. A repeat of the same alert for the same track is suppressed for the cooldown period.</p>
        </div>
      </section>
    </div>
  );
}

function EventLog({ cameras }: { cameras: Camera[] }) {
  const [type, setType] = useState("");
  const [cam, setCam] = useState("");
  const [rows, setRows] = useState<EventRow[] | null>(null);
  useEffect(() => {
    let live = true;
    const load = () => api.events({ type, camera_id: cam, limit: 25 }).then((r) => live && setRows(r)).catch(() => live && setRows(null));
    load();
    const t = setInterval(load, 3000);
    return () => { live = false; clearInterval(t); };
  }, [type, cam]);
  return (
    <section className="se-section" aria-labelledby="log-title">
      <SectionTitle id="log-title">Event log</SectionTitle>
      <div className="se-filters">
        <label className="se-field">Type
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All types</option>
            {Object.entries(EVENT_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        <label className="se-field">Camera
          <select value={cam} onChange={(e) => setCam(e.target.value)}>
            <option value="">All cameras</option>
            {cameras.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
      </div>
      <div className="ek-card se-panel">
        <div className="ek-table-wrap">
          <table className="ek-table" data-stack="true">
            <thead><tr><th scope="col">Time</th><th scope="col">Event</th><th scope="col">Camera</th><th scope="col">Where</th><th scope="col" data-num="true">Track</th><th scope="col" data-num="true">Confidence</th><th scope="col" data-num="true">Frame to event</th><th scope="col">Snapshot</th></tr></thead>
            <tbody>
              {rows?.length === 0 && <tr><td colSpan={8} className="ek-notmeasured">No events match. They are written as rules fire.</td></tr>}
              {rows === null && <tr><td colSpan={8} className="ek-notmeasured">Could not read the event log.</td></tr>}
              {rows?.map((e) => (
                <tr key={e.id}>
                  <th scope="row">{when(e.ts)}</th>
                  <td data-label="Event">{EVENT_LABEL[e.type] ?? e.type}{e.type === "line_crossing" && e.details.direction ? ` (${String(e.details.direction).replace(/_/g, " ")})` : ""}{e.type === "occupancy" ? ` (${e.details.count} of ${e.details.max})` : ""}{e.type === "dwell" ? ` (${e.details.seconds} s)` : ""}</td>
                  <td data-label="Camera">{cameras.find((c) => c.id === e.camera_id)?.name ?? e.camera_id}</td>
                  <td data-label="Where">{String(e.details.zone ?? e.details.line ?? e.zone_id ?? "")}</td>
                  <td data-num="true" data-label="Track">{e.track_id ?? "zone"}</td>
                  <td data-num="true" data-label="Confidence">{e.track_id == null ? "zone-level" : <Measured value={formatFixed(e.confidence, 2)} />}</td>
                  <td data-num="true" data-label="Frame to event"><Measured value={formatMs(e.latency_ms)} unit="ms" /></td>
                  <td data-label="Snapshot">{e.snapshot ? <a href={api.snapshotUrl(e.id)} target="_blank" rel="noreferrer">Open</a> : "none"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

function ZoneEditor({ cameras, onSaved }: { cameras: Camera[]; onSaved: () => void }) {
  const [camId, setCamId] = useState<string>("");
  const cam = cameras.find((c) => c.id === camId) ?? cameras[0];
  const [zones, setZones] = useState<Zone[]>([]);
  const [wires, setWires] = useState<Tripwire[]>([]);
  const [draft, setDraft] = useState<Draft>(null);
  const [name, setName] = useState("");
  const [status, setStatus] = useState<{ tone: "live" | "error"; text: string } | null>(null);
  const [frame, setFrame] = useState(0);

  useEffect(() => { if (cam) { setZones(cam.zones); setWires(cam.tripwires); setDraft(null); } }, [cam?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const t = setInterval(() => setFrame((f) => f + 1), 2000); return () => clearInterval(t); }, []);
  if (!cam) return null;

  const add = (p: Point) => setDraft((d) => {
    if (!d) return d;
    if (d.kind === "line" && d.points.length >= 2) return d;
    return { ...d, points: [...d.points, p] };
  });
  const finish = () => {
    if (!draft) return;
    const id = slug(name || `${draft.kind}-${Date.now() % 10000}`);
    if (draft.kind === "zone" && draft.points.length >= 3) setZones((z) => [...z, { id, name: name || "New zone", polygon: draft.points, kind: "restricted", classes: ["person"], dwell_s: null, max_occupancy: null }]);
    const [a, b] = draft.points;
    if (draft.kind === "line" && a && b) setWires((w) => [...w, { id, name: name || "New line", a, b, classes: ["person"], direction: "both" }]);
    setDraft(null); setName("");
  };
  const ready = draft && (draft.kind === "zone" ? draft.points.length >= 3 : draft.points.length === 2);
  const dirty = JSON.stringify(zones) !== JSON.stringify(cam.zones) || JSON.stringify(wires) !== JSON.stringify(cam.tripwires);
  const save = async () => {
    try { await api.saveRules(cam.id, zones, wires); setStatus({ tone: "live", text: "Saved. The agent applies it within a second." }); onSaved(); }
    catch (e) { setStatus({ tone: "error", text: e instanceof Error ? e.message : String(e) }); }
  };

  return (
    <section className="se-section" aria-labelledby="zones-title">
      <SectionTitle id="zones-title">Zones and tripwires</SectionTitle>
      <p className="se-lead">Draw on the camera frame. A zone needs three or more points; a tripwire needs two. Changes go live when you save, without restarting the agent.</p>
      <div className="se-editor">
        <div className="ek-card se-panel">
          <div className="se-filters">
            <label className="se-field">Camera
              <select value={cam.id} onChange={(e) => setCamId(e.target.value)}>{cameras.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
            </label>
          </div>
          <div className="se-feed se-feed--editor" style={{ aspectRatio: "16 / 9" }}>
            <img src={api.frameUrl(cam.id, frame)} alt={`Latest frame from ${cam.name}`} />
            <ZoneLayer zones={zones} tripwires={wires} occupancy={{}} draft={draft} onPoint={add} />
          </div>
          <div className="se-editor__bar">
            {!draft ? (
              <>
                <Button onClick={() => setDraft({ kind: "zone", points: [] })}>Draw zone</Button>
                <Button onClick={() => setDraft({ kind: "line", points: [] })}>Draw tripwire</Button>
              </>
            ) : (
              <>
                <label className="se-field se-field--inline">Name<input value={name} onChange={(e) => setName(e.target.value)} placeholder={draft.kind === "zone" ? "Loading bay" : "Door line"} /></label>
                <Button onClick={finish} disabled={!ready}>{draft.kind === "zone" ? `Close zone (${draft.points.length} points)` : `Add line (${draft.points.length} of 2)`}</Button>
                <Button onClick={() => setDraft(null)}>Cancel</Button>
              </>
            )}
          </div>
        </div>
        <div className="ek-card se-panel">
          <h3 className="se-h3">On {cam.name}</h3>
          <ul className="se-list">
            {zones.map((z) => (
              <li key={z.id}><span><strong>{z.name}</strong> {z.kind === "restricted" ? "restricted zone" : `occupancy zone${z.max_occupancy != null ? `, limit ${z.max_occupancy}` : ""}${z.dwell_s ? `, dwell ${z.dwell_s} s` : ""}`}</span>
                <button type="button" className="se-remove" onClick={() => setZones((all) => all.filter((x) => x.id !== z.id))} aria-label={`Remove ${z.name}`}>Remove</button></li>
            ))}
            {wires.map((w) => (
              <li key={w.id}><span><strong>{w.name}</strong> tripwire, {w.direction.replace(/_/g, " ")}</span>
                <button type="button" className="se-remove" onClick={() => setWires((all) => all.filter((x) => x.id !== w.id))} aria-label={`Remove ${w.name}`}>Remove</button></li>
            ))}
            {zones.length + wires.length === 0 && <li className="se-muted">No zones or tripwires on this camera.</li>}
          </ul>
          <Button onClick={save} disabled={!dirty}>Save to camera</Button>
          {status && <Notice tone={status.tone}>{status.text}</Notice>}
          {cam.ppe && <p className="se-muted">PPE rule: {cam.ppe}.</p>}
        </div>
      </div>
    </section>
  );
}

function Performance({ cameras, live }: { cameras: Camera[]; live: Live | null }) {
  const d = live?.device;
  const m = live?.median_ms;
  return (
    <section className="se-section" aria-labelledby="perf-title">
      <SectionTitle id="perf-title">This machine</SectionTitle>
      <p className="se-lead">Live readings from the desktop twin. They describe this development machine and are not device results.</p>
      <div className="se-two">
        <div className="ek-card se-panel">
          <dl className="ek-facts">
            <dt>CPU</dt><dd><Measured value={formatFixed(d?.cpu_percent, 0)} unit="%" /></dd>
            <dt>Memory</dt><dd><Measured value={d?.ram_used_mb != null && d.ram_total_mb != null ? `${(d.ram_used_mb / 1024).toFixed(1)} of ${(d.ram_total_mb / 1024).toFixed(1)} GB` : null} /></dd>
            <dt>Agent memory</dt><dd><Measured value={formatFixed(d?.process_rss_mb, 0)} unit="MB" /></dd>
            <dt>Temperature</dt><dd><Measured value={formatFixed(d?.temperature_c, 1)} unit="°C" /></dd>
            <dt>Runtime</dt><dd>{live?.runtime ? `${live.runtime.runtime} ${live.runtime.runtime_version}, ${live.runtime.provider}, ${live.runtime.threads ?? "default"} threads per stream` : "not yet measured"}</dd>
            <dt>Model version</dt><dd className="ek-mono">{live?.model_version ?? "none loaded"}</dd>
          </dl>
        </div>
        <div className="ek-card se-panel">
          <div className="ek-table-wrap">
            <table className="ek-table" data-stack="true">
              <thead><tr><th scope="col">Camera</th><th scope="col" data-num="true">Processed fps</th><th scope="col" data-num="true">Cap</th><th scope="col">Status</th></tr></thead>
              <tbody>{cameras.map((c) => (
                <tr key={c.id}><th scope="row">{c.name}</th><td data-num="true" data-label="Processed fps"><Measured value={formatFixed(c.fps, 2)} /></td><td data-num="true" data-label="Cap">{c.max_fps} fps</td><td data-label="Status">{c.status}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <dl className="ek-facts se-facts-tight">
            <dt>Detect, median</dt><dd><Measured value={formatMs(m?.detect)} unit="ms" /></dd>
            <dt>Frame, median</dt><dd><Measured value={formatMs(m?.frame)} unit="ms" /></dd>
            <dt>Frame to event</dt><dd><Measured value={formatMs(m?.event_latency)} unit="ms median" /></dd>
          </dl>
        </div>
      </div>
    </section>
  );
}

function CrossDevice() {
  const [records, setRecords] = useState<BenchmarkRecord[] | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { api.benchmarks().then((b) => setRecords([...b.twin, ...b.device])).catch(() => setFailed(true)); }, []);
  const twin = TARGETS.filter((t) => t.key === "twin");
  const devices = TARGETS.filter((t) => t.key !== "twin");
  const table = (targets: typeof TARGETS, dark: boolean) => (
    <div className="ek-table-wrap">
      <table className="ek-table" data-stack="true">
        <thead><tr><th scope="col">Target</th><th scope="col">Runtime</th><th scope="col">Run</th><th scope="col">Input</th><th scope="col" data-num="true">Median</th><th scope="col" data-num="true">p95</th><th scope="col" data-num="true">FPS</th></tr></thead>
        <tbody>
          {targets.flatMap((t) => {
            const mine = (records ?? []).filter(t.match).sort((a, b) => a.input_desc.localeCompare(b.input_desc) || a.kind.localeCompare(b.kind));
            if (!mine.length) return [<tr key={t.key}><th scope="row">{t.label}<small className="se-small">{t.note}</small></th><td colSpan={6} className="ek-notmeasured">{failed ? "Could not read the records (API not answering)." : "No run recorded on this hardware yet."}</td></tr>];
            return mine.map((r, i) => (
              <tr key={`${t.key}-${i}`}>
                <th scope="row">{t.label}{i === 0 && <small className="se-small">{t.note}</small>}</th>
                <td data-label="Runtime">{r.runtime} {r.runtime_version}, {r.precision.toUpperCase()}</td>
                <td data-label="Run">{r.kind === "end_to_end" ? "end to end" : r.kind.replace("_", " ")}</td>
                <td data-label="Input">{r.input_desc}</td>
                <td data-num="true" data-label="Median">{formatMs(r.latency.median_ms)} ms</td>
                <td data-num="true" data-label="p95">{formatMs(r.latency.p95_ms)} ms</td>
                <td data-num="true" data-label="FPS"><Measured value={formatFixed(r.throughput, 1)} /></td>
              </tr>
            ));
          })}
        </tbody>
      </table>
      {dark && null}
    </div>
  );
  return (
    <section className="se-section" aria-labelledby="xdev-title">
      <SectionTitle id="xdev-title">Same model, three hardware classes</SectionTitle>
      <p className="se-lead">YOLO26n on the same footage and rules. Twin and device records never share a table; device rows fill only from runs recorded on the named hardware with the scripts in <code>sentineledge/deploy/</code>.</p>
      <div className="se-stack">
        <div className="ek-card se-panel"><h3 className="se-h3">Desktop twin</h3><p className="se-muted se-note">This development machine. Not a device result.</p>{table(twin, false)}</div>
        <div className="ek-card se-panel se-dark"><h3 className="se-h3">Device record</h3><p className="se-muted se-note">Jetson Orin Nano and Raspberry Pi 4, measured on the board.</p>{table(devices, true)}</div>
      </div>
    </section>
  );
}
