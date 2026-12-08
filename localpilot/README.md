# LocalPilot: private on-device assistant

A maintenance assistant that runs entirely on the local machine. It answers questions from equipment manuals with document and page citations, says "I could not find that in the local documents" when they do not hold the answer, turns a technician's note into a structured work order that is saved only after a person confirms it, summarises SentinelEdge events for a shift, and takes voice input.

![cited answer](demo/01-cited-answer.png)

| Part | Path | Notes |
|---|---|---|
| Models | `models/fetch_models.py` | Qwen2.5-1.5B-Instruct GGUF Q4_K_M (Apache-2.0), bge-small-en-v1.5 ONNX (MIT), faster-whisper tiny.en; revisions pinned, sha256 sidecars |
| Retrieval | `api/localpilot/rag.py` | page-level chunks (manual page markers, or Markdown sections), bge embeddings on ONNX Runtime, cosine search over SQLite |
| Assistant | `api/localpilot/assistant.py` | weak retrieval answers "not found" without calling the model; otherwise numbered sources, and a GBNF grammar that lets each statement end only with a source number (or the exact not-found sentence) |
| Runtime | `api/localpilot/llm.py` | llama.cpp (llama-cpp-python, CPU AVX2), explicit ChatML prompt so token counts are exact; TTFT and tokens/s per call |
| Actions | `api/localpilot/actions.py` | work orders: grammar-constrained JSON, proposal, explicit confirmation, 5-minute expiry |
| API | `api/localpilot/app.py` | `/api/chat` (SSE), `/api/structured/work-order`, `/api/actions/{id}/confirm`, `/api/summarize/events`, `/api/transcribe`, `/api/model`, `/api/metrics`, `/api/health` |
| UI | `ui/` | chat with sources, citation chips, pipeline strip (retrieve, first token, generate), work orders, shift summary, measured results |
| Evaluation | `eval/run_eval.py` | 30 questions with gold pages + 6 unanswerable: retrieval recall@4, answer and citation accuracy, abstention; model-only TTFT and tokens/s |

## Run

```sh
foundation/scripts/dc --profile localpilot build
foundation/scripts/dc --profile localpilot run --rm localpilot-api python localpilot/models/fetch_models.py
foundation/scripts/dc --profile localpilot up -d                     # API on 127.0.0.1:8104, no downloads at run time
pnpm --filter @edge/localpilot-ui dev                                 # http://127.0.0.1:5104
docker run --rm --network none -v "$PWD":/work -w /work edge-portfolio/localpilot python localpilot/eval/run_eval.py
```

The evaluation runs with `--network none`: generation, retrieval and speech need no network.

## Results (this development machine)

Intel Core i5-1038NG7, 4 threads, Docker with no network. Source: `docs/benchmark-results/localpilot/evaluation_twin.json`.

| Measure | Result |
|---|---|
| Gold page in the top 4 sources | 30 of 30 (100 %) |
| Answer has every required fact | 27 of 30 (90 %) |
| Answer cites the gold page | 27 of 30 (90 %) |
| "Not found" on the 6 unanswerable questions | 6 of 6, no invented answers |
| Answer time, retrieval to last token (median) | 9.5 s |
| Generation with the citation grammar (median) | 7.9 tokens/s |
| Peak memory, model loaded | 2.6 GB |

Without the citation grammar the model cited the gold page in only 3 of 30 answers; the grammar raised that to 27 of 30 and answer accuracy from 86.7 % to 90 %, at a lower generation rate. Desktop applications were running during the runs, so timings vary (identical prompts took 16.8 s to 30.7 s to process). `run_eval.py --model-only` re-measures the model alone and keeps the question results.

## Limits

The three equipment manuals are written for this demo (their products do not exist); the repo's own deployment guides and model cards are indexed too. A 1.5 B model at Q4 is fast on a laptop CPU but can still misread a table or merge two facts; citations let the reader check. Apple MLX is not compared: this development machine is an Intel Mac.
