import { useEffect, useMemo, useState } from "react";
import { AppBar, Button, FeedStage, Measured, PipelineStrip, SectionTitle, StatusPill, formatFixed, formatMs, type Tone } from "@edge/ui-kit";
import { api, type Event, type Live, type MissionResult, type Site } from "./api";

function usePoll<T>(fn: () => Promise<T>, ms: number): T | null {
  const [v, setV] = useState<T | null>(null);
  useEffect(() => { let on = true; const run = () => fn().then((x) => on && setV(x)).catch(() => {}); run(); const t = setInterval(run, ms); return () => { on = false; clearInterval(t); }; }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return v;
}

/** Offline map: the site photo in metres, home at the centre, north up. */
function MapView({ site, live, track, events }: { site: Site; live: Live | null; track: [number, number, number][]; events: Event[] }) {
  const hM = site.height_px * site.gsd_m, wM = site.width_m;
  const x = (e: number) => ((e + wM / 2) / wM) * 1000;
  const y = (n: number) => ((hM / 2 - n) / hM) * (1000 * hM / wM);
  const H = 1000 * hM / wM;
  const plan = live?.plan?.waypoints ?? [];
  const p = live?.pose;
  return (
    <svg className="as-map" viewBox={`0 0 1000 ${H}`} role="img" aria-label="Survey map: plan, flight track and detections over the site photo">
      <image href={site.image} x={0} y={0} width={1000} height={H} preserveAspectRatio="none" />
      <rect x={0} y={0} width={1000} height={H} fill="rgba(33,33,33,0.25)" />
      {plan.length > 1 && <polyline className="as-plan" points={plan.map(([n, e]) => `${x(e)},${y(n)}`).join(" ")} />}
      {track.length > 1 && <polyline className="as-track" points={track.map(([n, e]) => `${x(e)},${y(n)}`).join(" ")} />}
      {events.map((ev) => <circle key={`${ev.mission}-${ev.id}`} className="as-pin" data-cls={ev.class_name} cx={x(ev.east)} cy={y(ev.north)} r={7} />)}
      <circle className="as-home" cx={x(0)} cy={y(0)} r={9} />
      {p && !live?.stale && (
        <g transform={`translate(${x(p.e)} ${y(p.n)}) rotate(${p.yaw})`}>
          <path className="as-drone" d="M0,-18 L12,14 L0,7 L-12,14 Z" />
        </g>
      )}
    </svg>
  );
}

export function App() {
  const site = usePoll(api.site, 60000);
  const live = usePoll(api.live, 400);
  const track = usePoll(api.track, 1500) ?? [];
  const events = usePoll(api.events, 2000) ?? [];
  const evaluation = usePoll(api.evaluation, 15000);
  const [busy, setBusy] = useState(false);
  const flying = !!live && !live.stale && (live.state?.armed ?? false);
  const tone: Tone = !live || live.stale ? "idle" : live.control.link ? "live" : "warn";
  const pill = !live || live.stale ? "Sim · no downlink" : !live.control.link ? "Sim · link down, storing" : flying ? "Sim · in flight" : "Sim · on ground";
  const st = live?.stage_ms;
  const stages = useMemo(() => [
    { key: "render", label: "Capture", ms: st?.render ?? null }, { key: "detect", label: "Detect", ms: st?.detect ?? null },
    { key: "geotag", label: "Geotag", ms: st?.geotag ?? null }, { key: "store", label: "Store", ms: st?.store ?? null },
  ], [st]);
  const set = async (c: Partial<{ perception: boolean; link: boolean }>) => { setBusy(true); try { await api.control(c); } finally { setBusy(false); } };
  const prog = live?.state?.progress;
  const missions = evaluation?.evaluation?.missions ?? [];

  return (
    <>
      <AppBar name="AeroScan" identity={["yolo26n", "ONNX Runtime", "PX4 SITL", "5 Hz"]} end={<StatusPill label={pill} tone={tone} title={`AeroScan ground station: ${pill}`} />} />
      <main>
        <div className="as-stage">
          <div className="as-mapcol">
          <section className="as-mapwrap" aria-labelledby="map-title">
            <SectionTitle id="map-title" size="md" tone="dark">Survey · {live?.mission ?? "no mission"}</SectionTitle>
            {site ? <MapView site={site} live={live} track={track} events={events.filter((ev) => ev.mission === live?.mission)} /> : <div className="as-map as-map--empty">Loading the offline map</div>}
            <p className="as-legend"><span className="as-key as-key--plan" /> plan <span className="as-key as-key--track" /> flown <span className="as-key as-key--pin" /> vehicle <span className="as-key as-key--pin as-key--person" /> person (synced detections, this mission) · basemap is the local site photo, no tiles from the internet</p>
          </section>
            <div className="as-strip">
              <p className="as-muted">Last camera frame on the companion computer{live?.health?.detect_ms_median != null ? `, detector median ${formatMs(live.health.detect_ms_median)} ms over the last 50 frames` : ""}. Measured on this development machine.</p>
              <PipelineStrip emphasis="detect" emptyText="waiting for a frame" stages={stages} />
            </div>
          </div>
          <aside className="as-side">
            <div className="as-cam" style={{ aspectRatio: "16 / 9" }}>
              <FeedStage label="Downlink camera" fit="contain" sourceSize={live?.frame_size ? { width: live.frame_size[0], height: live.frame_size[1] } : null}
                detections={(live?.detections ?? []).map((d, i) => ({ ...d, class_id: i }))}
                slot={!live || live.stale ? <div className="as-msg"><strong>No downlink</strong><p>Start the simulation and the companion.</p></div> : undefined}>
                {live && !live.stale && <img src={`/api/frame.jpg?t=${live.t}`} alt="" />}
              </FeedStage>
            </div>
            <section className="ek-card as-card" aria-labelledby="tel-title">
              <SectionTitle id="tel-title" size="md">Telemetry</SectionTitle>
              <dl className="as-tel">
                <div><dt>Altitude</dt><dd><Measured value={formatFixed(live?.pose?.alt, 1)} unit="m" /></dd></div>
                <div><dt>Mode</dt><dd className="as-small">{live?.state?.mode?.replace("FlightMode.", "") ?? "not yet measured"}</dd></div>
                <div><dt>Battery</dt><dd><Measured value={formatFixed(live?.state?.battery, 0)} unit="%" /></dd></div>
                <div><dt>Waypoint</dt><dd>{prog ? `${prog[0]} / ${prog[1]}` : "–"}</dd></div>
                <div><dt>Roll / pitch</dt><dd className="as-small">{live?.pose ? `${live.pose.roll.toFixed(1)}° / ${live.pose.pitch.toFixed(1)}°` : "–"}</dd></div>
                <div><dt>Objects</dt><dd>{live?.objects ?? 0}</dd></div>
              </dl>
              <div className="as-switches">
                <Button pressed={live?.control.perception ?? true} disabled={busy} onClick={() => void set({ perception: !(live?.control.perception ?? true) })}>{live?.control.perception === false ? "Perception off" : "Perception on"}</Button>
                <Button pressed={live?.control.link ?? true} disabled={busy} onClick={() => void set({ link: !(live?.control.link ?? true) })}>{live?.control.link === false ? "Link down" : "Link up"}</Button>
              </div>
              <p className="as-muted">Perception is advisory: switching it off never changes the flight. With the link down, events are kept on board and sent when it returns{live?.health ? ` (${live.health.unsynced} waiting now)` : ""}.</p>
            </section>
          </aside>
        </div>


        <div className="as-sections">
          <section aria-labelledby="ev-title">
            <SectionTitle id="ev-title">Synced detections</SectionTitle>
            <p className="as-lead">One row per object, geotagged at the moment its frame was taken. People are pixelated before a crop is stored.</p>
            <div className="ek-card as-panel">
              <div className="ek-table-wrap">
                <table className="ek-table" data-stack="true">
                  <thead><tr><th scope="col">Crop</th><th scope="col">Object</th><th scope="col" data-num="true">North, east (m)</th><th scope="col" data-num="true">Lat, lon</th><th scope="col" data-num="true">Altitude</th><th scope="col" data-num="true">Yaw</th><th scope="col" data-num="true">Frame to event</th></tr></thead>
                  <tbody>
                    {events.length === 0 && <tr><td colSpan={7} className="ek-notmeasured">No events synced yet.</td></tr>}
                    {events.slice(0, 12).map((ev) => (
                      <tr key={`${ev.mission}-${ev.id}`}>
                        <th scope="row">{ev.crop ? <img className="as-crop" src={`/api/crops/${ev.crop}`} alt={`${ev.class_name} crop${ev.blurred ? ", pixelated" : ""}`} /> : "none"}</th>
                        <td data-label="Object">{ev.class_name} {ev.confidence.toFixed(2)}{ev.blurred ? " (pixelated)" : ""}</td>
                        <td data-num="true" data-label="North, east">{ev.north.toFixed(1)}, {ev.east.toFixed(1)}</td>
                        <td data-num="true" data-label="Lat, lon">{ev.lat.toFixed(6)}, {ev.lon.toFixed(6)}</td>
                        <td data-num="true" data-label="Altitude">{ev.alt_m.toFixed(1)} m</td>
                        <td data-num="true" data-label="Yaw">{ev.yaw_deg.toFixed(0)}°</td>
                        <td data-num="true" data-label="Frame to event">{formatMs(ev.latency_ms)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <section aria-labelledby="mis-title">
            <SectionTitle id="mis-title">Missions</SectionTitle>
            <p className="as-lead">Each simulated flight scored against reference positions of the same site. The camera delay column is the sync experiment: frames rendered from an older pose than their timestamp says.</p>
            <div className="ek-card as-panel">
              <div className="ek-table-wrap">
                <table className="ek-table" data-stack="true">
                  <thead><tr><th scope="col">Mission</th><th scope="col" data-num="true">Camera delay</th><th scope="col" data-num="true">Found</th><th scope="col" data-num="true">Geotag error, median</th><th scope="col" data-num="true">p95</th><th scope="col" data-num="true">Frame to event</th><th scope="col" data-num="true">FPS</th><th scope="col" data-num="true">Dropped</th><th scope="col" data-num="true">Crops per hour</th></tr></thead>
                  <tbody>
                    {missions.length === 0 && <tr><td colSpan={9} className="ek-notmeasured">No mission scored yet. Run aeroscan/eval/evaluate.py after a flight.</td></tr>}
                    {missions.map((m: MissionResult) => (
                      <tr key={m.mission}>
                        <th scope="row">{m.mission}</th>
                        <td data-num="true" data-label="Camera delay">{(m.camera_delay_s * 1000).toFixed(0)} ms</td>
                        <td data-num="true" data-label="Found">{m.matched} of {m.reference_objects}</td>
                        <td data-num="true" data-label="Geotag error, median"><Measured value={formatFixed(m.geotag_error_m_median, 2)} unit="m" /></td>
                        <td data-num="true" data-label="p95"><Measured value={formatFixed(m.geotag_error_m_p95, 2)} unit="m" /></td>
                        <td data-num="true" data-label="Frame to event"><Measured value={formatMs(m.frame_to_event_ms?.median)} unit="ms" /></td>
                        <td data-num="true" data-label="FPS"><Measured value={formatFixed(m.sustained_fps, 1)} /></td>
                        <td data-num="true" data-label="Dropped">{(m.dropped_rate * 100).toFixed(1)} %</td>
                        <td data-num="true" data-label="Crops per hour"><Measured value={formatFixed(m.crop_mb_per_flight_hour, 1)} unit="MB" /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <section aria-labelledby="hl-title">
            <SectionTitle id="hl-title">Companion computer</SectionTitle>
            <div className="ek-card as-panel">
              <dl className="ek-facts">
                <dt>CPU</dt><dd><Measured value={formatFixed(live?.health?.cpu_percent, 0)} unit="%" /></dd>
                <dt>Memory</dt><dd><Measured value={formatFixed(live?.health?.rss_mb, 0)} unit="MB resident" /></dd>
                <dt>Temperature</dt><dd><Measured value={formatFixed(live?.health?.temperature_c, 1)} unit="°C" /></dd>
                <dt>Frames</dt><dd>{live?.health ? `${live.health.frames} processed, ${live.health.dropped} over the 200 ms budget` : "not yet measured"}</dd>
                <dt>Hardware</dt><dd>Desktop twin (this development machine). Jetson Orin Nano: not yet measured.</dd>
              </dl>
            </div>
          </section>

          <section aria-labelledby="safe-title">
            <SectionTitle id="safe-title">Safety and privacy</SectionTitle>
            <div className="as-prose">
              <p>PX4 flies the uploaded survey and owns every failsafe. The companion never sends a position or velocity command; perception only records what it sees, and it can be switched off in flight.</p>
              <p>Crops of people are pixelated before they are written. Events stay on board until the ground station confirms receipt, and only confirmed events are removed by the retention policy.</p>
              <p>This is a simulation with PX4 SITL over a photographed site. Any real flight needs the operator's permissions, visual line of sight, and a pilot who can take control at all times.</p>
            </div>
          </section>
        </div>
      </main>
    </>
  );
}
