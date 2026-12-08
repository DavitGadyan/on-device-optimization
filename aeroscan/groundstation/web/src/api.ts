export interface Pose { n: number; e: number; alt: number; roll: number; pitch: number; yaw: number }
export interface Live {
  mission?: string; t?: number; stale: boolean; pose?: Pose;
  state?: { mode: string; battery: number | null; in_air: boolean; progress: [number, number]; armed: boolean };
  detections?: { x1: number; y1: number; x2: number; y2: number; class_name: string; confidence: number }[];
  frame_size?: [number, number]; objects?: number; frames?: number; dropped?: number;
  stage_ms?: { render: number | null; detect: number | null; geotag: number | null; store: number | null };
  perception?: boolean; camera_delay_s?: number;
  health?: { cpu_percent: number; rss_mb: number; temperature_c: number | null; frames: number; dropped: number; detect_ms_median: number | null; unsynced: number } | null;
  plan?: { mission: string; waypoints: [number, number, number][]; alt_m: number; spacing_m: number; speed_m_s: number } | null;
  control: { perception: boolean; link: boolean };
}
export interface Site { image: string; width_px: number; height_px: number; width_m: number; gsd_m: number; source: string }
export interface Event { id: number; mission: string; frame_ts: number; ts: number; class_name: string; confidence: number; north: number; east: number; lat: number; lon: number; alt_m: number; roll_deg: number; pitch_deg: number; yaw_deg: number; crop: string | null; blurred: number; latency_ms: number; received: number }
export interface MissionResult { mission: string; camera_delay_s: number; alt_m: number; speed_m_s: number; objects: number; reference_objects: number; matched: number; recall: number | null; geotag_error_m_median: number | null; geotag_error_m_p95: number | null; frame_to_event_ms: { median: number; p95: number; n: number } | null; detect_ms: { median: number; p95: number; n: number } | null; frames: number; dropped: number; dropped_rate: number; sustained_fps: number | null; crop_mb_per_flight_hour: number | null }

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status} ${(await r.text()).slice(0, 200)}`);
  return r.json() as Promise<T>;
}

export const api = {
  site: () => json<Site>("/api/site"),
  live: () => json<Live>("/api/live"),
  track: () => json<[number, number, number][]>("/api/track"),
  events: () => json<Event[]>("/api/events"),
  evaluation: () => json<{ evaluation: { missions: MissionResult[] } | null }>("/api/benchmarks"),
  control: (c: Partial<{ perception: boolean; link: boolean }>) => json<{ perception: boolean; link: boolean }>("/api/control", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(c) }),
};
