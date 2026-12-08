import type { BenchmarkRecord } from "@edge/ui-kit";

export interface Settings { precision: "fp32" | "int8"; vad: boolean; partial_every_s: number; min_silence_ms: number }
export interface Diagnostics {
  device: string; runtime: string; providers: string[]; qnn: string; precision: string | null; threads: number;
  settings: Settings; audio: { sample_rate: number; format: string; vad_frame_ms: number };
  commands: { name: string; label: string; confirm: boolean; phrases: string[] }[];
  thresholds: { accept: number; clarify: number; margin: number; confirm_window_s: number };
  actions: { recording: boolean; process: string };
  models: { precision: string; encoder?: { size_bytes: number; sha256: string; version: string }; decoder?: { size_bytes: number; sha256: string; version: string } }[];
}
export interface StreamMsg {
  kind: "speech_start" | "partial" | "final" | "decision" | "error";
  text?: string; audio_start_s?: number; audio_end_s?: number; compute_ms?: number; stream_s?: number;
  timings_ms?: { features: number; encoder: number; decoder: number }; confidence?: number; rtf?: number;
  decision?: "run" | "confirm" | "clarify" | "ignored" | "cancelled" | "nothing_pending"; intent?: string | null;
  message?: string; action?: string | null; intent_ms?: number; state?: { recording: boolean; process: string };
}
export interface StreamRow { wer: number; first_partial_compute_ms_median: number | null; final_compute_ms_median: number | null; final_compute_ms_p95: number | null; vad_end_of_utterance_hangover_ms: number | null; rtf: number }
export interface PrecisionResult {
  clean: { wer: number; rtf_median: number; timings_median_ms?: Record<string, number> };
  white_10db: { wer: number; rtf_median: number }; babble_5db: { wer: number; rtf_median: number };
  streaming: Record<string, StreamRow>;
  commands: { intent_accuracy: number; commands: number; no_action_on_other_speech: number; other_utterances: number; voices: string[] };
}
export interface Evaluation { dataset: string; utterances: number; audio_s: number; threads: number; results: Record<string, PrecisionResult> }

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status} ${(await r.text()).slice(0, 200)}`);
  return r.json() as Promise<T>;
}

export const api = {
  diagnostics: () => json<Diagnostics>("/api/diagnostics"),
  settings: (s: Settings) => json<Settings>("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(s) }),
  benchmarks: () => json<{ twin: BenchmarkRecord[]; device: BenchmarkRecord[]; evaluation: Evaluation | null }>("/api/benchmarks"),
  socketUrl: () => `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/audio`,
};
