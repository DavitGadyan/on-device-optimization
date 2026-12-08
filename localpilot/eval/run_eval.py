"""LocalPilot evaluation on this machine.

    python localpilot/eval/run_eval.py

1. RAG: the 36 fixed questions (30 answerable with a gold page, 6 not answerable). Scores retrieval recall@4, answer
   correctness (every required fact present), citation of the gold page, and abstention on the unanswerable ones.
2. Model only: a fixed ~500-token prompt and 128 generated tokens, 5 runs after a warm-up, for TTFT and tokens/s.
Writes docs/benchmark-results/localpilot/evaluation_twin.json and BenchmarkRecords.
"""

from __future__ import annotations

import json
import sys
import os
import statistics
import time
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.benchmark.harness import latency_stats, save_record
from edge_shared.device_metrics import device_description
from edge_shared.schemas import BenchmarkRecord
from localpilot.assistant import Assistant
from localpilot.llm import GenStats, Model
from localpilot.rag import Embedder, Index, corpus_files

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts/localpilot"
OUT = ROOT / "docs/benchmark-results/localpilot"
GGUF = ART / "qwen2.5-1.5b-instruct-q4_k_m.gguf"


def main() -> None:
    threads = int(os.environ.get("LP_THREADS", "4"))
    hw = {**device_description(), **({"device": os.environ["TWIN_DEVICE_NAME"]} if os.environ.get("TWIN_DEVICE_NAME") else {})}
    meta = artifact_io.verify(GGUF)
    emb = Embedder(ART / "bge-small-en-v1.5")
    index = Index(Path("/tmp/lp-eval-index.db"), emb)
    n_chunks = index.rebuild(corpus_files(ROOT), ROOT)
    model = Model(GGUF, threads=threads)
    model.load()
    assistant = Assistant(index, model)
    items = json.loads((ROOT / "localpilot/eval/questions.json").read_text())["items"]

    only = "--model-only" in sys.argv  # re-measure the model alone; keep the recorded question results
    rows, ttft, gen_tps, prompt_tps, totals = [], [], [], [], []
    for it in ([] if only else items):
        hits = index.search(it["question"], 4)
        in_top4 = any(c.doc == it["doc"] and c.page == it["page"] for c, _ in hits) if it["answerable"] else None
        a = assistant.answer(it["question"])
        text = a.text.lower()
        correct = it["answerable"] and not a.abstained and all(m.lower() in text for m in it["must_contain"])
        cites_gold = it["answerable"] and any(a.sources[n - 1]["doc"] == it["doc"] and a.sources[n - 1]["page"] == it["page"] for n in a.cited)
        if a.stats.completion_tokens:
            ttft.append(a.stats.prompt_eval_ms)
            totals.append(a.stats.total_ms + a.retrieve_ms)
            if a.stats.gen_tps:
                gen_tps.append(a.stats.gen_tps)
            if a.stats.prompt_tps:
                prompt_tps.append(a.stats.prompt_tps)
        rows.append({"id": it["id"], "question": it["question"], "answer": a.text, "cited": a.cited, "abstained": a.abstained,
                     "top_score": a.sources[0]["score"] if a.sources else None, "retrieval_hit": in_top4, "correct": correct,
                     "cites_gold": cites_gold, "ttft_ms": round(a.stats.prompt_eval_ms, 1), "gen_tps": a.stats.gen_tps})
        print(it["id"], "hit" if in_top4 else "-", "ok" if correct else ("abstain" if a.abstained else "x"), a.text[:80].replace("\n", " "), flush=True)

    if only:
        result = json.loads((OUT / "evaluation_twin.json").read_text())
    else:
        ans = [r for r in rows if r["retrieval_hit"] is not None]
        una = [r for r in rows if r["retrieval_hit"] is None]
        result = {
            "model": meta.source_checkpoint, "threads": threads, "index_chunks": n_chunks, "questions": len(ans), "unanswerable": len(una),
            "retrieval_recall_at_4": round(sum(r["retrieval_hit"] for r in ans) / len(ans), 4),
            "answer_accuracy": round(sum(r["correct"] for r in ans) / len(ans), 4),
            "citation_accuracy": round(sum(r["cites_gold"] for r in ans) / len(ans), 4),
            "abstain_accuracy": round(sum(r["abstained"] for r in una) / len(una), 4),
            "false_answers_on_unanswerable": sum(not r["abstained"] for r in una),
            "wrongly_abstained_on_answerable": sum(r["abstained"] for r in ans),
            "ttft_ms_median": round(statistics.median(ttft), 1) if ttft else None,
            "gen_tps_median": round(statistics.median(gen_tps), 2) if gen_tps else None,
            "prompt_tps_median": round(statistics.median(prompt_tps), 1) if prompt_tps else None,
            "total_ms_median": round(statistics.median(totals), 1) if totals else None,
            "rows": rows,
        }

    # Model only: fixed prompt, fixed generation length.
    filler = " ".join(c.text for c in index.chunks[:6])[:2400]
    messages = [{"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": f"Read this text and then write a long, detailed summary of it.\n\n{filler}"}]
    runs = []
    model.llm.reset()
    for i in range(6):
        st = GenStats()
        for _ in model.stream_chat(messages, max_tokens=128, temperature=0.0, stats=st):
            pass
        if i:
            runs.append(st)
        model.llm.reset()  # llama.cpp reuses a matching prompt prefix; the next run must process the whole prompt
    result["model_only"] = {"prompt_tokens": runs[0].prompt_tokens, "generated_tokens_median": statistics.median(r.completion_tokens for r in runs),
                            "ttft_ms_median": round(statistics.median(r.prompt_eval_ms for r in runs), 1),
                            "gen_tps_median": round(statistics.median(r.gen_tps for r in runs if r.gen_tps), 2),
                            "prompt_tps_median": round(statistics.median(r.prompt_tps for r in runs if r.prompt_tps), 1),
                            "peak_rss_mb": round(max(r.peak_rss_mb or 0 for r in runs), 1), "load_ms": round(model.load_ms, 1)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation_twin.json").write_text(json.dumps(result, indent=1))

    import llama_cpp
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    common = dict(project="localpilot", is_desktop_twin=True, device=str(hw["device"]), soc=hw.get("soc"), ram_gb=hw.get("ram_gb"),
                  os=str(hw["os"]), os_version=str(hw["os_version"]), runtime="llama.cpp",
                  runtime_version=f"llama-cpp-python {llama_cpp.__version__}", provider="CPU (AVX2)", threads=threads,
                  model_name="qwen2.5-1.5b-instruct", model_version=meta.model_version, artifact_sha256=meta.sha256,
                  artifact_size_bytes=meta.size_bytes, precision="mixed", throughput_unit="tokens_per_s")
    mo = result["model_only"]
    save_record(BenchmarkRecord(record_id=f"localpilot_twin_llamacpp_qwen2.5-1.5b_q4km_model_only_{stamp}", kind="model_only",
                                input_desc=f"Q4_K_M GGUF; {mo['prompt_tokens']}-token prompt, 128 generated tokens, temperature 0",
                                warmup_iterations=1, measured_iterations=len(runs), latency=latency_stats([r.prompt_eval_ms for r in runs]),
                                throughput=mo["gen_tps_median"], peak_rss_mb=mo["peak_rss_mb"],
                                notes="latency = time to first token; throughput = generation tokens/s after the first token.", **common), OUT / "twin")
    if not only:
        save_record(BenchmarkRecord(record_id=f"localpilot_twin_llamacpp_qwen2.5-1.5b_q4km_rag_{stamp}", kind="end_to_end",
                                  input_desc=f"RAG over {n_chunks} pages, top 4 sources per question, {len(rows)} questions",
                                  warmup_iterations=1, measured_iterations=len(totals), latency=latency_stats(totals),
                                  throughput=result["gen_tps_median"],
                                  accuracy={k: result[k] for k in ("retrieval_recall_at_4", "answer_accuracy", "citation_accuracy", "abstain_accuracy")},
                                  accuracy_dataset="localpilot/eval/questions.json (30 answerable, 6 unanswerable)",
                                  notes="latency = retrieval + full answer generation per question.", **common), OUT / "twin")
    print({k: v for k, v in result.items() if k != "rows"})


if __name__ == "__main__":
    main()
