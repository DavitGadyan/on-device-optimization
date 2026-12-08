import type { BenchmarkRecord } from "@edge/ui-kit";

export interface Source { n: number; doc: string; title: string; page: number; source: string; kind: string; score: number; text: string }
export interface Metrics { kind: string; prompt_tokens: number; completion_tokens: number; ttft_ms: number; generate_ms: number; total_ms: number; prompt_tps: number | null; gen_tps: number | null; retrieve_ms: number | null; peak_rss_mb: number | null; abstained: boolean }
export interface Done { text: string; cited: number[]; abstained: boolean; reason: string; metrics: Metrics }
export interface ModelInfo {
  llm: { name: string; source: string | null; quantization: string; sha256: string | null; size_bytes: number | null; license: string | null; context: number; threads: number; runtime: string; load_ms: number };
  embeddings: { name: string; runtime: string; dim: number }; speech: { name: string; runtime: string };
  index: { chunks: number; documents: [string, string, string][] };
}
export interface WorkOrder { asset: string; problem: string; action: string; priority: "low" | "medium" | "high"; parts: string[] }
export interface Evaluation {
  questions: number; unanswerable: number; retrieval_recall_at_4: number; answer_accuracy: number; citation_accuracy: number;
  abstain_accuracy: number; false_answers_on_unanswerable: number; ttft_ms_median: number; gen_tps_median: number; prompt_tps_median: number; total_ms_median: number;
}

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status} ${(await r.text()).slice(0, 300)}`);
  return r.json() as Promise<T>;
}

export const api = {
  health: () => json<{ status: string; documents: number }>("/api/health"),
  model: () => json<ModelInfo>("/api/model"),
  benchmarks: () => json<{ twin: BenchmarkRecord[]; evaluation: Evaluation | null }>("/api/benchmarks"),
  workOrder: (note: string) => json<{ proposal_id: string; work_order: WorkOrder; metrics: Metrics }>("/api/structured/work-order", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) }),
  confirm: (id: string) => json<WorkOrder & { id: string }>(`/api/actions/${id}/confirm`, { method: "POST" }),
  cancel: (id: string) => json<{ cancelled: boolean }>(`/api/actions/${id}/cancel`, { method: "POST" }),
  workOrders: () => json<(WorkOrder & { id: string; confirmed: number })[]>("/api/work-orders"),
  summarize: (source: string) => json<{ source: string; events: number; summary: string; metrics: Metrics }>(`/api/summarize/events?source=${source}`, { method: "POST" }),
  transcribe: (blob: Blob) => { const f = new FormData(); f.append("audio", blob, "note.webm"); return json<{ text: string; audio_s: number; transcribe_ms: number }>("/api/transcribe", { method: "POST", body: f }); },

  /** POST + server-sent events. */
  async chat(question: string, on: { sources: (s: Source[]) => void; token: (t: string) => void; done: (d: Done) => void }) {
    const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) });
    if (!r.ok || !r.body) throw new Error(`${r.status} ${await r.text()}`);
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.search(/\r?\n\r?\n/)) >= 0) {
        const block = buf.slice(0, i);
        buf = buf.slice(i).replace(/^\r?\n\r?\n/, "");
        const ev = /event: (\w+)/.exec(block)?.[1];
        const data = block.split(/\r?\n/).filter((l) => l.startsWith("data: ")).map((l) => l.slice(6)).join("\n");
        if (!ev || !data) continue;
        const payload = JSON.parse(data);
        if (ev === "sources") on.sources(payload);
        else if (ev === "token") on.token(payload);
        else if (ev === "done") on.done(payload);
      }
    }
  },
};
