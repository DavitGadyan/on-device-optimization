# LocalPilot: Upwork portfolio item

## Title

Private Offline AI Assistant for Manuals: Local LLM, RAG, Citations

## Project description

Offline maintenance assistant that answers from equipment manuals on the local machine. Retrieval finds the pages; a 1.5 B model (Qwen2.5, llama.cpp, CPU) writes the answer. A grammar makes every statement end with its source page. When the manuals do not have the answer, it says so. Notes become structured work orders, saved only after a person confirms. In a 36-question test with no network, it found the right page every time. 90 % of answers were correct and cited that page. All 6 unanswerable questions got "not found".

## Longer description (case study)

- **Constraint:** manuals stay on site, answers must be checkable, and the assistant must not invent values or procedures.
- **Design:** page-level retrieval (bge-small on ONNX Runtime, SQLite). If the best page scores below a threshold, the answer is "not found" and the model is not called. Otherwise the top 4 pages go to Qwen2.5-1.5B-Instruct Q4_K_M on llama.cpp with an explicit ChatML prompt. Work orders use a JSON-schema grammar and a confirm step that expires after 5 minutes. Voice input uses faster-whisper tiny.en.
- **Measured on the development machine** (Intel Core i5-1038NG7, 4 threads, Docker with no network; `docs/benchmark-results/localpilot/`):

  | Measure | Result |
  |---|---|
  | Right page in the top 4 | 30 / 30 |
  | Correct answer | 27 / 30 (90 %) |
  | Cites the right page | 27 / 30 (90 %) |
  | "Not found" when it should | 6 / 6 |
  | Answer time (median) | 9.5 s |
  | Peak memory | 2.6 GB |

- **Finding:** without the grammar the 1.5 B model ignored the instruction to cite and cited the right page in 3 of 30 answers. With the grammar: 27 of 30, and answer accuracy rose from 86.7 % to 90 %. The cost is a lower generation rate (7.9 tokens/s).
- **Limits:** the three manuals are written for this demo. Timings come from a laptop with desktop apps running.

## Skills / tags

Large Language Model, Retrieval Augmented Generation, llama.cpp, Local LLM, Qwen, On-Device AI, Offline AI, Python, FastAPI, React, TypeScript, ONNX Runtime, Prompt Engineering

## Files

| File | Use |
|---|---|
| `localpilot-assistant.mp4` | 60 s: a cited answer, a "not found" answer, a note turned into a work order and confirmed, the measured results |
| `01-cited-answer.png` | Thumbnail: answer with its source page and the retrieved pages |
| `02-not-in-documents.png` | The assistant refuses a question the manuals do not answer |
| `03-work-order.png` | Structured work order waiting for confirmation |
| `04-evaluation.png` | Fixed question set results and the model details |
