import type { BenchmarkRecord, Detection } from "@edge/ui-kit";

export type Point = [number, number];
export interface Zone { id: string; name: string; polygon: Point[]; kind: "restricted" | "occupancy"; classes: string[]; dwell_s: number | null; max_occupancy: number | null }
export interface Tripwire { id: string; name: string; a: Point; b: Point; classes: string[]; direction: "both" | "left_to_right" | "right_to_left" }
export interface Camera { id: string; name: string; source: string; max_fps: number; zones: Zone[]; tripwires: Tripwire[]; status: string; stale: boolean; fps: number | null; occupancy: Record<string, number>; ppe: string | null }
export interface RuntimeInfo { runtime: string; runtime_version: string; provider: string; precision: string; input_shape: number[]; threads: number | null }
export interface DeviceMetrics { cpu_percent: number | null; ram_used_mb: number | null; ram_total_mb: number | null; process_rss_mb: number | null; temperature_c: number | null }
export type StageMs = Record<"ingest" | "detect" | "track" | "rules" | "event", number | null>;
export interface Live {
  camera_id: string; status: string; stale: boolean; frame_index?: number; source_size?: [number, number];
  detections?: (Detection & { track_id: number })[]; occupancy?: Record<string, number>; last_frame_ms?: StageMs;
  median_ms?: StageMs & { frame: number | null; event_latency: number | null }; processed?: number; fps?: number | null;
  ppe?: string; model_version?: string; runtime?: RuntimeInfo; device?: DeviceMetrics;
}
export interface EventRow { id: number; ts: number; camera_id: string; type: string; zone_id: string | null; track_id: number | null; class_name: string | null; confidence: number | null; model_version: string; snapshot: string | null; latency_ms: number | null; details: Record<string, string | number> }
export interface Summary { hours: number; by_type: Record<string, number>; total: number; event_latency_median_ms: number | null; event_latency_samples: number }

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status} ${(await r.text()).slice(0, 200)}`);
  return r.json() as Promise<T>;
}

export const api = {
  cameras: () => json<Camera[]>("/api/cameras"),
  live: (id: string) => json<Live>(`/api/live/${id}`),
  events: (q: { camera_id?: string; type?: string; limit?: number } = {}) => {
    const p = new URLSearchParams(Object.entries(q).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]));
    return json<EventRow[]>(`/api/events?${p}`);
  },
  summary: () => json<Summary>("/api/events/summary"),
  benchmarks: () => json<{ twin: BenchmarkRecord[]; device: BenchmarkRecord[] }>("/api/benchmarks"),
  saveRules: (id: string, zones: Zone[], tripwires: Tripwire[]) =>
    json<Camera>(`/api/config/cameras/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ zones, tripwires }) }),
  frameUrl: (id: string, n?: number) => `/api/frame/${id}.jpg?f=${n ?? 0}`,
  snapshotUrl: (eventId: number) => `/api/events/${eventId}/snapshot`,
};

export const EVENT_LABEL: Record<string, string> = {
  intrusion: "Zone intrusion",
  line_crossing: "Line crossing",
  dwell: "Dwell time",
  occupancy: "Occupancy over limit",
  ppe_violation: "PPE missing",
};
