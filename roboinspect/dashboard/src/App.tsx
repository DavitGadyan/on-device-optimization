import { useEffect, useState } from "react";
import { AppBar, Measured, PipelineStrip, SectionTitle, StatusPill, formatFixed, formatMs, type Tone } from "@edge/ui-kit";

interface Det { class: string; confidence: number; cx: number; cy: number; w: number; h: number; angle: number }
interface Status { t: number; receive_to_message_ms: number; sim_age_ms: number; inference_ms: number; age_ms: number; frames: number; dropped: number; decision: "pick" | "no-action" | "idle"; reason: string; target: { class: string; confidence: number; xyz: number[] | null; yaw_deg: number | null } | null; model_version: string; calibration: string; detections: Det[] }
interface Stats { receive_to_message_ms_median: number | null; receive_to_message_ms_p95: number | null; sim_age_ms_median: number | null; position_error_mm_median: number | null; position_error_mm_p95: number | null; yaw_error_deg_median: number | null; samples: number; pick_rate: number | null; no_action_rate: number | null; frames: number; dropped: number }
interface State { status: Status | null; truth: { batch?: number; parts: { name: string; class: string; x: number; y: number; yaw: number }[] }; joints: Record<string, number>; picks: { t: number; target: number[]; yaw_deg: number; ok: boolean; cycle_s: number }[]; last_error: { part: string; class: string; position_mm: number; yaw_deg: number | null } | null; stats: Stats }
interface Bench { evaluation: { detector?: { mAP50: number; "mAP50-95": number } | null; position_error_mm_median?: number | null; position_error_mm_p95?: number | null; yaw_error_deg_median?: number | null; receive_to_message_ms_median?: number | null; no_action_rate?: number | null; samples?: number; window_minutes?: number; recorded_at?: string } | null; twin: { input_desc: string; latency: { median_ms: number; p95_ms: number }; runtime: string; runtime_version: string; kind: string }[] }

// Calibrated camera (sim/calibration.yaml): 640 x 480, fx = fy = 554.26, looking straight down from (0.5, 0, 1.40), image top = +x.
const K = { fx: 554.26, cx: 320, cy: 240 }, CAM = { x: 0.5, y: 0.0, z: 1.4 }, BELT = 0.4;
const toPx = (x: number, y: number): [number, number] => { const d = CAM.z - BELT; return [K.cx - (K.fx * (y - CAM.y)) / d, K.cy - (K.fx * (x - CAM.x)) / d]; };

function obbPoints(d: Det) {
  const c = Math.cos(d.angle), s = Math.sin(d.angle);
  return ([[1, 1], [-1, 1], [-1, -1], [1, -1]] as const).map(([a, b]) => `${d.cx + (c * a * d.w - s * b * d.h) / 2},${d.cy + (s * a * d.w + c * b * d.h) / 2}`).join(" ");
}

export function App() {
  const [st, setSt] = useState<State | null>(null);
  const [off, setOff] = useState(false);
  const [bench, setBench] = useState<Bench | null>(null);
  const [frame, setFrame] = useState(0);
  useEffect(() => {
    const run = () => fetch("/api/state").then((r) => r.json()).then((s: State) => { setSt(s); setOff(false); setFrame((f) => f + 1); }).catch(() => setOff(true));
    run(); const t = setInterval(run, 300);
    fetch("/api/benchmarks").then((r) => r.json()).then(setBench).catch(() => {});
    return () => clearInterval(t);
  }, []);
  const s = st?.status;
  const stale = !s || Date.now() / 1000 - s.t > 6; // software-rendered camera: frames can be several seconds apart under load
  const tone: Tone = off ? "error" : stale ? "idle" : s?.decision === "pick" ? "live" : s?.decision === "no-action" ? "warn" : "idle";
  const pill = off ? "Sim · bridge offline" : stale ? "Sim · waiting for camera" : s?.decision === "pick" ? "Sim · pick target sent" : s?.decision === "no-action" ? "Sim · no action" : "Sim · belt empty";
  const [ox, oy] = toPx(0.5, 0), [xx, xy] = toPx(0.6, 0), [yx, yy] = toPx(0.5, 0.1);
  const tgt = s?.target?.xyz ? toPx(s.target.xyz[0]!, s.target.xyz[1]!) : null;
  const lastPick = st?.picks[0];
  const ev = bench?.evaluation;
  const current = !stale && !off; // the decision card shows only a fresh result
  const ageS = s ? Math.max(0, Date.now() / 1000 - s.t) : null;

  return (
    <>
      <AppBar name="RoboInspect" identity={["yolo11n-obb", "ONNX Runtime", "ROS 2 Jazzy", "Gazebo"]} end={<StatusPill label={pill} tone={tone} title={`RoboInspect: ${pill}`} />} />
      <main>
        <div className="ri-stage">
          <div className="ri-feedcol">
          <section className="ri-feed" aria-labelledby="feed-title">
            <SectionTitle id="feed-title" size="md" tone="dark">Overhead camera · conveyor</SectionTitle>
            <div className="ri-frame">
              {!stale && <img src={`/api/frame.jpg?f=${frame}`} alt="" />}
              {!stale && <svg viewBox="0 0 640 480" preserveAspectRatio="xMidYMid meet" aria-label="Detections, robot axes and pick target">
                <g className="ri-axes"><line x1={ox} y1={oy} x2={xx} y2={xy} className="ri-ax-x" /><line x1={ox} y1={oy} x2={yx} y2={yy} className="ri-ax-y" /><text x={xx + 6} y={xy - 4}>x</text><text x={yx - 14} y={yy + 4}>y</text></g>
                {s?.detections.map((d, i) => (
                  <g key={i} className="ri-obb" data-cls={d.class}><polygon points={obbPoints(d)} /><text x={d.cx + d.w / 2 + 4} y={d.cy - d.h / 2}>{d.class} {d.confidence.toFixed(2)}</text></g>
                ))}
                {tgt && <g className="ri-target" data-decision={s?.decision}><circle cx={tgt[0]} cy={tgt[1]} r={14} /><line x1={tgt[0] - 22} y1={tgt[1]} x2={tgt[0] + 22} y2={tgt[1]} /><line x1={tgt[0]} y1={tgt[1] - 22} x2={tgt[0]} y2={tgt[1] + 22} /></g>}
              </svg>}
              {stale && <div className="ri-msg"><strong>{off ? "The bridge is not running" : "Waiting for the simulated camera"}</strong><p>Start the cell: foundation/scripts/dc --profile roboinspect up</p></div>}
            </div>
          </section>
            <div className="ri-strip">
              <p className="ri-muted">Last frame. "Received to pose" covers inference and the transform to the robot frame, from the image reaching the perception node to the published pose. Measured on this development machine.</p>
              <PipelineStrip emphasis="infer" emptyText="waiting for a frame" stages={[
                { key: "infer", label: "Inference", ms: s?.inference_ms ?? null },
                { key: "c2m", label: "Received to pose", ms: s?.receive_to_message_ms ?? null },
                { key: "pick", label: "Pick cycle", ms: lastPick ? lastPick.cycle_s * 1000 : null },
              ]} />
            </div>
          </div>
          <aside className="ri-side">
            <section className="ek-card ri-card" data-decision={s?.decision ?? "idle"} aria-labelledby="dec-title">
              <SectionTitle id="dec-title" size="md">Decision</SectionTitle>
              <p className="ri-decision" data-current={current}>{s && current ? <><span className="ek-dot" data-tone={s.decision === "pick" ? "live" : s.decision === "no-action" ? "warn" : "idle"} aria-hidden="true" />{s.decision === "pick" ? "Pick" : s.decision === "no-action" ? "No action" : "Idle"}</> : <span className="ek-notmeasured">{off ? "bridge not answering" : ageS != null ? `no current result (last ${ageS.toFixed(0)} s ago)` : "not yet known"}</span>}</p>
              <p className="ri-muted">{s?.reason ?? "waiting for perception"}</p>
              <dl className="ri-facts">
                <div><dt>Target</dt><dd>{s?.target ? `${s.target.class} ${s.target.confidence.toFixed(2)}` : "none"}</dd></div>
                <div><dt>Base frame</dt><dd>{s?.target?.xyz ? `${(s.target.xyz[0]! * 1000).toFixed(0)}, ${(s.target.xyz[1]! * 1000).toFixed(0)}, ${(s.target.xyz[2]! * 1000).toFixed(0)} mm` : "none"}</dd></div>
                <div><dt>Yaw</dt><dd>{s?.target?.yaw_deg != null ? `${s.target.yaw_deg.toFixed(1)}°` : "none"}</dd></div>
                <div><dt>Last pick, error vs true pose</dt><dd>{st?.last_error ? `${st.last_error.position_mm.toFixed(1)} mm${st.last_error.yaw_deg != null ? `, ${st.last_error.yaw_deg.toFixed(1)}°` : ""}` : "not yet measured"}</dd></div>
              </dl>
            </section>
            <section className="ek-card ri-card" aria-labelledby="arm-title">
              <SectionTitle id="arm-title" size="md">Panda arm</SectionTitle>
              <ul className="ri-joints">
                {Object.entries(st?.joints ?? {}).filter(([n]) => n.includes("joint")).slice(0, 7).map(([n, v]) => (
                  <li key={n}><span>{n.replace("panda_", "")}</span><span className="ri-bar"><span style={{ left: `calc(50% + ${Math.max(-1, Math.min(1, v / 2.9)) * 50}% - 0.25rem)` }} /></span><span>{v.toFixed(2)}</span></li>
                ))}
                {Object.keys(st?.joints ?? {}).length === 0 && <li className="ri-muted">No joint states yet (MoveIt not running).</li>}
              </ul>
              <p className="ri-muted">{lastPick ? `Last pick ${lastPick.ok ? "completed" : "failed"} in ${lastPick.cycle_s.toFixed(1)} s (MoveIt 2, mock hardware).` : "No pick executed yet."}</p>
            </section>
          </aside>
        </div>
        <div className="ri-sections">
          <section aria-labelledby="acc-title">
            <SectionTitle id="acc-title">Accuracy and safety gate</SectionTitle>
            <div className="ek-card ri-panel">
              <dl className="ri-kpis">
                <div><dt>Detector mAP50-95</dt><dd><Measured value={formatFixed(bench?.evaluation?.detector?.["mAP50-95"], 3)} /></dd></div>
                <div><dt>Pick point error, median</dt><dd><Measured value={formatFixed(ev?.position_error_mm_median, 1)} unit="mm" /></dd></div>
                <div><dt>Pick point error, p95</dt><dd><Measured value={formatFixed(ev?.position_error_mm_p95, 1)} unit="mm" /></dd></div>
                <div><dt>Yaw error, median</dt><dd><Measured value={formatFixed(ev?.yaw_error_deg_median, 1)} unit="°" /></dd></div>
                <div><dt>Image received to pose published, median</dt><dd><Measured value={formatMs(ev?.receive_to_message_ms_median)} unit="ms" /></dd></div>
                <div><dt>No-action share</dt><dd><Measured value={ev?.no_action_rate != null ? `${(ev.no_action_rate * 100).toFixed(1)} %` : null} /></dd></div>
              </dl>
              <p className="ri-muted">Recorded run{ev?.recorded_at ? ` of ${ev.recorded_at.slice(0, 10)}` : ""}: {ev?.samples ?? 0} frames at the end of a {ev?.window_minutes ?? "?"}-minute run, this development machine. Errors compare the published pick point with the simulator's true part pose. The gate refuses a target older than 500 ms, below 0.60 confidence, or outside the reachable area.</p>
              <p className="ri-muted">This session, live ({st?.stats.samples ?? 0} frames): pick point error {formatFixed(st?.stats.position_error_mm_median, 1) ?? "not yet measured"} mm, received to pose {formatMs(st?.stats.receive_to_message_ms_median) ?? "not yet measured"} ms. Not a recorded result.</p>
            </div>
          </section>
          <section aria-labelledby="cal-title">
            <SectionTitle id="cal-title">Frames and calibration</SectionTitle>
            <div className="ek-card ri-panel">
              <dl className="ek-facts">
                <dt>Robot frame</dt><dd>panda_link0 (base_link) at the origin; belt top at z = 400 mm</dd>
                <dt>Camera</dt><dd>640 × 480, 60° horizontal field of view, fx = fy = 554.26 px, 1.0 m above the belt, image top = +x</dd>
                <dt>Extrinsic</dt><dd>sim/calibration.yaml (sim-2026-12-07); on a real cell, replaced by a hand-eye calibration</dd>
                <dt>Message</dt><dd>vision_msgs/Detection2DArray on /roboinspect/detections; geometry_msgs/PoseStamped on /roboinspect/pick_target</dd>
                <dt>Model</dt><dd className="ek-mono">{s?.model_version ?? "not loaded"}</dd>
                <dt>Jetson TensorRT</dt><dd className="ek-notmeasured">not yet measured</dd>
              </dl>
            </div>
          </section>
          <section aria-labelledby="safe-title">
            <SectionTitle id="safe-title">Safety note</SectionTitle>
            <div className="ri-prose"><p>This is a perception prototype in simulation, not a certified safety system. Object detection does not replace safety-rated scanners, interlocks, emergency stops or certified robot safety functions. When perception is unsure or out of date, the robot receives nothing and stays where it is.</p></div>
          </section>
        </div>
      </main>
    </>
  );
}
