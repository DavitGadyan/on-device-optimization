"""EdgeVoice evaluation on the desktop twin (or any machine that runs ONNX Runtime).

    python edgevoice/benchmarks/evaluate.py --precision fp32 int8 --threads 2

For each model precision:
  * WER on the frozen 100-utterance LibriSpeech set (batch: whole utterance in one call), with jiwer's English
    normalisation applied the same way to reference and hypothesis.
  * The same set under noise: white noise at 10 dB SNR, and babble (4 other speakers) at 5 dB SNR.
  * Streaming runs that feed audio in chunks (160 / 320 / 640 ms) with VAD on and off, and record first-partial
    latency, end-of-utterance-to-final latency, and RTF.
  * Intent accuracy and no-action rate on the 40 spoken command clips.
Writes BenchmarkRecords (kind end_to_end / model_only) and one evaluation JSON under docs/benchmark-results/edgevoice/.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import jiwer
import numpy as np
import soundfile as sf
from edge_shared import artifact as artifact_io
from edge_shared.benchmark.harness import latency_stats, save_record
from edge_shared.device_metrics import device_description
from edge_shared.schemas import BenchmarkRecord
from edgevoice_core.asr import WhisperOnnx
from edgevoice_core.intents import CommandSession
from edgevoice_core.stream import StreamingTranscriber
from edgevoice_core.vad import Segmenter, SileroVad

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts/edgevoice"
DATA = ROOT / "edgevoice/data"
OUT = ROOT / "docs/benchmark-results/edgevoice"
NORM = jiwer.Compose([jiwer.ToLowerCase(), jiwer.RemovePunctuation(), jiwer.RemoveMultipleSpaces(), jiwer.Strip(),
                      jiwer.ReduceToListOfListOfWords()])


def load(path: Path) -> np.ndarray:
    a, sr = sf.read(path, dtype="float32")
    assert sr == 16000, path
    return a


def mix(clean: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    noise = np.resize(noise, clean.shape)
    p_s, p_n = np.mean(clean ** 2), np.mean(noise ** 2) + 1e-12
    return (clean + noise * np.sqrt(p_s / (p_n * 10 ** (snr_db / 10)))).astype(np.float32)


def wer(refs: list[str], hyps: list[str]) -> float:
    return float(jiwer.wer(refs, hyps, reference_transform=NORM, hypothesis_transform=NORM))


def model(precision: str, threads: int) -> WhisperOnnx:
    enc, dec = ART / f"whisper_tiny_en_encoder_{precision}.onnx", ART / f"whisper_tiny_en_decoder_{precision}.onnx"
    artifact_io.verify(enc)
    artifact_io.verify(dec)
    return WhisperOnnx(enc, dec, ART / "whisper_tokenizer.json", ART / "mel_filters_80x201.npy", threads=threads)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--precision", nargs="+", default=["fp32", "int8"])
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--device-name", default=os.environ.get("TWIN_DEVICE_NAME"))
    ap.add_argument("--device", action="store_true", help="record as a target device, not the desktop twin")
    a = ap.parse_args()
    twin = not a.device
    hw = {**device_description(), **({"device": a.device_name} if a.device_name else {})}
    lst = json.loads((DATA / "librispeech_test_clean_100.json").read_text())
    test = lst["test"][: a.limit]
    audio = {u["id"]: load(DATA / "cache" / f"{u['id']}.wav") for u in test + lst["babble"]}
    rng = np.random.default_rng(2026)
    babble_ids = [b["id"] for b in lst["babble"]]
    babble = {u["id"]: sum(np.resize(audio[i], audio[u["id"]].shape) for i in rng.choice(babble_ids, 4, replace=False))
              for u in test}
    white = {u["id"]: rng.standard_normal(audio[u["id"]].shape).astype(np.float32) for u in test}
    cmd = json.loads((DATA / "commands/manifest.json").read_text())
    vad_path = str(ART / "silero_vad.onnx")
    report = {"dataset": lst["source"], "utterances": len(test), "audio_s": round(sum(u["duration_s"] for u in test), 1),
              "threads": a.threads, "results": {}}
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    OUT.mkdir(parents=True, exist_ok=True)
    rec_dir = OUT / ("twin" if twin else _slug(hw["device"]))

    for prec in a.precision:
        asr = model(prec, a.threads)
        asr.transcribe(np.zeros(16000, np.float32))  # warm-up
        res: dict = {}
        refs = [u["text"] for u in test]
        for cond, make in (("clean", lambda u: audio[u["id"]]),
                           ("white_10db", lambda u: mix(audio[u["id"]], white[u["id"]], 10)),
                           ("babble_5db", lambda u: mix(audio[u["id"]], babble[u["id"]], 5))):
            hyps, rtfs, totals = [], [], []
            for u in test:
                r = asr.transcribe(make(u), max_tokens=224)
                hyps.append(r.text)
                rtfs.append(r.rtf)
                totals.append(sum(r.timings_ms.values()))
            res[cond] = {"wer": round(wer(refs, hyps), 4), "rtf_median": round(float(np.median(rtfs)), 4),
                         "examples": [{"ref": refs[i], "hyp": hyps[i]} for i in range(3)]}
            if cond == "clean":
                batch_lat = totals
                res["clean"]["timings_median_ms"] = {k: round(float(np.median([asr.transcribe(audio[u['id']]).timings_ms[k]
                                                                                for u in test[:10]])), 1) for k in ("features", "encoder", "decoder")}
            print(prec, cond, res[cond]["wer"], res[cond]["rtf_median"], flush=True)

        # Streaming: chunk size and VAD on/off. Latency is compute time after the audio that triggers the event arrived.
        stream_res = {}
        for chunk_ms in (160, 320, 640):
            for use_vad in (True, False):
                if not use_vad and chunk_ms != 320:
                    continue
                st = StreamingTranscriber(asr, Segmenter(SileroVad(vad_path) if use_vad else None), partial_every_s=1.0)
                hyps, first_partial, final_lat, compute = [], [], [], 0.0
                for u in test[:20]:
                    st.reset()
                    x = np.concatenate([np.zeros(8000, np.float32), audio[u["id"]], np.zeros(16000, np.float32)])
                    step = int(16 * chunk_ms)
                    texts, got_partial = [], False
                    for i in range(0, len(x), step):
                        t0 = time.perf_counter()
                        evs = st.push(x[i:i + step])
                        dt = (time.perf_counter() - t0) * 1e3
                        compute += dt
                        for ev in evs:
                            if ev.kind == "partial" and not got_partial:
                                first_partial.append(dt)
                                got_partial = True
                            if ev.kind == "final":
                                texts.append(ev.text)
                                final_lat.append(dt)
                    for ev in st.flush():
                        texts.append(ev.text)
                    hyps.append(" ".join(texts))
                key = f"chunk{chunk_ms}ms_vad{'on' if use_vad else 'off'}"
                audio_s = sum(len(audio[u["id"]]) for u in test[:20]) / 16000 + 1.5 * 20
                stream_res[key] = {
                    "wer": round(wer([u["text"] for u in test[:20]], hyps), 4),
                    "first_partial_compute_ms_median": round(float(np.median(first_partial)), 1) if first_partial else None,
                    "final_compute_ms_median": round(float(np.median(final_lat)), 1) if final_lat else None,
                    "final_compute_ms_p95": round(float(np.percentile(final_lat, 95)), 1) if final_lat else None,
                    "vad_end_of_utterance_hangover_ms": 320 if use_vad else None,
                    "rtf": round(compute / 1000 / audio_s, 4),
                }
                print(prec, key, stream_res[key], flush=True)
        res["streaming"] = stream_res

        # Commands: intent accuracy and the no-action rate on distractor speech.
        sess_hits = total = distract_ok = distract = 0
        for item in cmd["items"]:
            r = asr.transcribe(load(DATA / "commands" / item["file"]))
            d = CommandSession().handle(r.text, now=0)
            if item["intent"] in (None, "confirm"):
                distract += 1
                distract_ok += d.kind in ("ignored", "nothing_pending", "clarify")
            else:
                total += 1
                sess_hits += d.intent is not None and d.intent.name == item["intent"] and d.kind in ("run", "confirm")
        res["commands"] = {"intent_accuracy": round(sess_hits / total, 4), "commands": total,
                           "no_action_on_other_speech": round(distract_ok / distract, 4), "other_utterances": distract,
                           "voices": sorted({i["voice"] for i in cmd["items"]})}
        print(prec, "commands", res["commands"], flush=True)
        report["results"][prec] = res

        meta = artifact_io.load_meta(ART / f"whisper_tiny_en_encoder_{prec}.onnx")
        import onnxruntime as ort
        rec = BenchmarkRecord(
            record_id=f"edgevoice_{_slug(hw['device'])[:28]}_onnxruntime_whisper-tiny-en_{prec}_batch_{stamp}",
            project="edgevoice", kind="end_to_end", is_desktop_twin=twin, device=str(hw["device"]), soc=hw.get("soc"),
            ram_gb=hw.get("ram_gb"), os=str(hw["os"]), os_version=str(hw["os_version"]), runtime="onnxruntime",
            runtime_version=ort.__version__, provider=asr.providers[0], threads=a.threads, model_name="whisper-tiny.en",
            model_version=meta.model_version, artifact_sha256=meta.sha256, artifact_size_bytes=meta.size_bytes, precision=prec,
            input_desc="16 kHz mono; whole utterance (2-15 s) per call; features + encoder + greedy decoder",
            warmup_iterations=1, measured_iterations=len(batch_lat), latency=latency_stats(batch_lat),
            throughput=res["clean"]["rtf_median"], throughput_unit="rtf",
            accuracy={"wer_clean": res["clean"]["wer"], "wer_white_10db": res["white_10db"]["wer"],
                      "wer_babble_5db": res["babble_5db"]["wer"], "intent_accuracy": res["commands"]["intent_accuracy"]},
            accuracy_dataset=f"{lst['source']}, {len(test)} utterances, seed 2026",
            notes="throughput = median real-time factor (compute time / audio time; below 1 is faster than real time). Latency = whole-utterance transcription time.",
        )
        print(save_record(rec, rec_dir))
    path = OUT / f"evaluation_{'twin' if twin else _slug(hw['device'])}.json"
    if path.exists():  # evaluating one precision keeps the other precisions' results
        old = json.loads(path.read_text())
        report["results"] = {**old.get("results", {}), **report["results"]}
    path.write_text(json.dumps(report, indent=1))


def _slug(s: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


if __name__ == "__main__":
    main()
