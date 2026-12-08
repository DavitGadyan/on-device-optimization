import { useCallback, useEffect, useMemo, useState } from "react";
import { AppBar, FeedStage, PipelineStrip, SectionTitle, StatusPill, formatMs, type Tone } from "@edge/ui-kit";
import { api, EVENT_LABEL, type Camera, type EventRow, type Live, type Summary } from "./api";
import { ZoneLayer } from "./ZoneLayer";
import { Sections } from "./Sections";

function usePoll<T>(fn: () => Promise<T>, ms: number, deps: unknown[] = []): [T | null, string | null, () => void] {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(() => {
    fn().then((d) => { setData(d); setError(null); }).catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    run();
    const t = setInterval(run, ms);
    return () => clearInterval(t);
  }, [run, ms]);
  return [data, error, run];
}

/** Keeps the previous frame on screen until the next one has loaded, so the feed never flashes empty. */
function usePreloaded(url: string | null): string | null {
  const [shown, setShown] = useState<string | null>(null);
  useEffect(() => {
    if (!url) return;
    const img = new Image();
    img.onload = () => setShown(url);
    img.src = url;
    return () => { img.onload = null; };
  }, [url]);
  return shown;
}

const time = (ts: number) => new Date(ts * 1000).toISOString().slice(11, 19) + " UTC"; // one clock everywhere: UTC

export function App() {
  const [cameras, camError, reloadCameras] = usePoll(api.cameras, 2000);
  const [selected, setSelected] = useState<string | null>(null);
  const camId = selected ?? cameras?.[0]?.id ?? null;
  const [live] = usePoll<Live | null>(() => (camId ? api.live(camId) : Promise.resolve(null)), 300, [camId]);
  const [recent] = usePoll<EventRow[]>(() => api.events({ limit: 3 }), 1500);
  const [summary] = usePoll<Summary>(api.summary, 3000);
  const camera: Camera | undefined = cameras?.find((c) => c.id === camId);
  const frameSrc = usePreloaded(camId && live && !live.stale ? api.frameUrl(camId, live.frame_index) : null);

  const offline = camError !== null;
  const liveCount = cameras?.filter((c) => !c.stale).length ?? 0;
  const tone: Tone = offline ? "error" : liveCount > 0 ? "live" : "idle";
  const pill = offline ? "Twin · API offline" : `Twin · ${liveCount}/${cameras?.length ?? 0} live`;
  const rt = live?.runtime;
  const identity = rt ? ["yolo26n", rt.runtime === "onnxruntime" ? "ONNX Runtime" : rt.runtime, rt.precision, `${rt.input_shape[3]} x ${rt.input_shape[2]}`] : [];

  const stages = useMemo(() => {
    const m = live?.last_frame_ms;
    return [
      { key: "ingest", label: "Ingest", ms: m?.ingest ?? null },
      { key: "detect", label: "Detect", ms: m?.detect ?? null },
      { key: "track", label: "Track", ms: m?.track ?? null },
      { key: "rules", label: "Rules", ms: m?.rules ?? null },
      { key: "event", label: "Event", ms: m?.event ?? null },
    ];
  }, [live]);

  return (
    <>
      <AppBar name="SentinelEdge" identity={identity} end={<StatusPill label={pill} tone={tone} title={`SentinelEdge desktop twin: ${pill}`} />} />
      <main>
        <div className="se-stage">
          <div className="se-feedcol">
            <div className="se-tabs" role="tablist" aria-label="Cameras">
              {cameras?.map((c) => (
                <button key={c.id} role="tab" type="button" aria-selected={c.id === camId} className="se-tab" onClick={() => setSelected(c.id)}>
                  <span className="ek-dot" data-tone={c.stale ? "error" : "live"} aria-hidden="true" />
                  {c.name}
                  <span className="se-tab__meta">{c.stale ? c.status : c.fps != null ? `${c.fps.toFixed(1)} fps` : c.status}</span>
                </button>
              ))}
            </div>
            <div className="se-feed" style={{ aspectRatio: live?.source_size ? `${live.source_size[0]} / ${live.source_size[1]}` : "16 / 9" }}>
              <FeedStage
                label={camera?.name ?? "Camera"}
                fit="contain"
                sourceSize={live?.source_size ? { width: live.source_size[0], height: live.source_size[1] } : null}
                detections={live?.detections?.map((d) => ({ ...d, class_name: `${d.class_name} #${d.track_id}` })) ?? []}
                slot={!live || live.stale ? <div className="se-feed__msg" role="status"><strong>{offline ? "The local API is not running" : live?.status ?? "Waiting for the edge agent"}</strong><p>Start it with <code>foundation/scripts/dc --profile sentineledge up -d</code>.</p></div> : undefined}
              >
                {frameSrc && live && !live.stale && <img src={frameSrc} alt="" />}
              </FeedStage>
              {camera && <ZoneLayer zones={camera.zones} tripwires={camera.tripwires} occupancy={live?.occupancy ?? {}} draft={null} />}
            </div>
            <div className="se-strip">
              <p className="se-muted">Last frame on {camera?.name ?? "the camera"}{live?.median_ms?.frame != null ? ` · median frame ${formatMs(live.median_ms.frame)} ms` : ""}. Measured on this machine, not on a target device.</p>
              <PipelineStrip emphasis="detect" emptyText="waiting for a frame" stages={stages} />
            </div>
          </div>

          <aside className="se-side">
            <section className="ek-card se-card" aria-labelledby="occ-title">
              <SectionTitle id="occ-title" size="md">Occupancy</SectionTitle>
              <ul className="se-occ">
                {cameras?.flatMap((c) => c.zones.map((z) => {
                  const n = c.id === live?.camera_id && live ? live.occupancy?.[z.id] : c.occupancy[z.id]; // the camera on screen uses the 0.3 s live poll, as the feed labels do
                  const over = z.max_occupancy != null && n != null && n > z.max_occupancy;
                  return (
                    <li key={`${c.id}-${z.id}`} data-over={over}>
                      <span className="se-occ__n">{n ?? <span className="ek-notmeasured se-occ__none">no reading</span>}</span>
                      <span className="se-occ__name">{z.name}<small>{c.name}{z.max_occupancy != null ? ` · limit ${z.max_occupancy}` : z.kind === "restricted" ? " · restricted" : ""}</small>
                        {over && <small className="se-over"><span className="ek-dot" data-tone="error" aria-hidden="true" /> over limit</small>}</span>
                    </li>
                  );
                }))}
              </ul>
            </section>
            <section className="ek-card se-card" aria-labelledby="ev-title">
              <SectionTitle id="ev-title" size="md">Events</SectionTitle>
              <p className="se-muted">{offline ? "The local API is not answering; events cannot be read." : summary ? `${summary.total} in the last 24 h` : "Loading"}{summary?.event_latency_median_ms != null && !offline ? ` · frame to event ${formatMs(summary.event_latency_median_ms)} ms median` : ""}</p>
              {recent && recent.length === 0 && <p className="se-muted">No events yet. They appear here as soon as a rule fires.</p>}
              <ol className="se-recent">
                {recent?.map((e) => (
                  <li key={e.id}>
                    {e.snapshot ? <img src={api.snapshotUrl(e.id)} alt="" loading="lazy" /> : <span className="se-recent__noimg" />}
                    <div>
                      <strong>{EVENT_LABEL[e.type] ?? e.type}</strong>
                      <span>{String(e.details.zone ?? e.details.line ?? e.zone_id ?? "")}{e.track_id != null ? ` · track ${e.track_id}` : ""}</span>
                      <span className="se-muted">{time(e.ts)} · {cameras?.find((c) => c.id === e.camera_id)?.name ?? e.camera_id}</span>
                    </div>
                  </li>
                ))}
              </ol>
            </section>
          </aside>
        </div>


        <Sections cameras={cameras ?? []} live={live} onSaved={reloadCameras} offline={offline} />
      </main>
    </>
  );
}
