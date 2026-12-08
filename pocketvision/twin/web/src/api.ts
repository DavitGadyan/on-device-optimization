import type { AccuracyRecord, ArtifactMeta, BenchmarkRecord, InferenceResult, RuntimeInfo } from "@edge/ui-kit";

export interface ModelEntry {
  artifact: string;
  meta: ArtifactMeta;
  accuracy: AccuracyRecord | null;
}

export interface ModelsResponse {
  active: string | null;
  runtime: RuntimeInfo | null;
  models: ModelEntry[];
}

export interface BenchmarksResponse {
  device: BenchmarkRecord[];
  twin: BenchmarkRecord[];
}

/** One answer from the detect socket. */
export interface DetectMessage {
  frame_id: number;
  result: InferenceResult;
  /** Server-side JPEG decode of the uploaded frame. */
  decode_ms: number;
  /** Everything the server did for this frame, receipt to reply. */
  server_total_ms: number;
}

async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(`${url} answered ${response.status}${detail ? `: ${detail.slice(0, 200)}` : ""}`);
  }
  return (await response.json()) as T;
}

export const api = {
  models: () => getJson<ModelsResponse>("/api/models"),
  selectModel: (artifact: string) =>
    getJson<ModelsResponse>("/api/model", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ artifact }),
    }),
  benchmarks: () => getJson<BenchmarksResponse>("/api/benchmarks"),
  runTwinBenchmark: () => getJson<BenchmarkRecord>("/api/benchmark", { method: "POST" }),
};

export function detectSocketUrl(): string {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  return `${scheme}://${location.host}/ws/detect`;
}
