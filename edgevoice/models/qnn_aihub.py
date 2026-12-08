"""Whisper tiny.en on a real Snapdragon NPU through Qualcomm AI Hub (hosted devices), recorded as device results.

    qai-hub configure --api_token <token>          # once, on the machine that runs this
    python edgevoice/models/qnn_aihub.py --device "Samsung Galaxy S24 (Family)"

The same ONNX files the apps use are compiled for ONNX Runtime with the QNN execution provider, then profiled on
the hosted phone. The profile says which unit ran each operator; the record keeps the NPU share, because a model
that loads with QNN is not the same as a model that runs on the NPU (spec 4.3).
The no-KV-cache decoder takes a growing token list; AI Hub needs fixed shapes, so it is profiled at 8 tokens,
the typical length of a command. Longer dictation costs more per step and is not covered by this record.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.schemas import BenchmarkRecord, LatencyStats

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts/edgevoice"
OUT = ROOT / "docs/benchmark-results/edgevoice"


def main() -> None:
    import qai_hub as hub

    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="Samsung Galaxy S24 (Family)")
    ap.add_argument("--precision", default="fp32", choices=["fp32"], help="FP32 graph; AI Hub runs it in FP16 on the HTP")
    a = ap.parse_args()
    device = hub.Device(a.device)
    parts = {
        "encoder": (ART / f"whisper_tiny_en_encoder_{a.precision}.onnx", {"input_features": ((1, 80, 3000), "float32")}),
        "decoder": (ART / f"whisper_tiny_en_decoder_{a.precision}.onnx",
                    {"input_ids": ((1, 8), "int64"), "encoder_hidden_states": ((1, 1500, 384), "float32")}),
    }
    summary = {"device": a.device, "parts": {}}
    for part, (path, specs) in parts.items():
        meta = artifact_io.verify(path)
        compile_job = hub.submit_compile_job(model=str(path), device=device, input_specs=specs,
                                             options="--target_runtime onnx --compute_unit npu", name=f"edgevoice-{part}")
        target = compile_job.get_target_model()
        if target is None:
            summary["parts"][part] = {"compile_failed": compile_job.get_status().message, "job": compile_job.url}
            continue
        profile_job = hub.submit_profile_job(model=target, device=device, name=f"edgevoice-{part}-profile")
        prof = profile_job.download_profile()
        ex = prof["execution_summary"]
        units = Counter(op.get("compute_unit", "?") for op in prof.get("execution_detail", []))
        total = sum(units.values()) or 1
        times_ms = [t / 1000 for t in ex.get("all_inference_times", [])] or [ex["estimated_inference_time"] / 1000]
        s = sorted(times_ms)
        pct = lambda p: s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]  # noqa: E731
        npu = units.get("NPU", 0) / total
        summary["parts"][part] = {"compile_job": compile_job.url, "profile_job": profile_job.url, "ops": dict(units),
                                  "npu_share": round(npu, 4), "median_ms": round(pct(50), 3)}
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        rec = BenchmarkRecord(
            record_id=f"edgevoice_aihub-{a.device.lower().replace(' ', '-').replace('(', '').replace(')', '')}_qnn_whisper-tiny-en-{part}_{a.precision}_{stamp}",
            project="edgevoice", kind="model_only", is_desktop_twin=False, device=f"{a.device} (Qualcomm AI Hub)",
            soc=prof.get("device", {}).get("chipset") if isinstance(prof.get("device"), dict) else None,
            os="Android", os_version=str(prof.get("device", {}).get("os", "see AI Hub job")) if isinstance(prof.get("device"), dict) else "see AI Hub job",
            runtime="onnxruntime", runtime_version="AI Hub ONNX Runtime", provider="QNNExecutionProvider (HTP)",
            model_name=f"whisper-tiny.en-{part}", model_version=meta.model_version, artifact_sha256=meta.sha256,
            artifact_size_bytes=meta.size_bytes, precision=a.precision,
            input_desc=", ".join(f"{k} {'x'.join(map(str, v[0]))}" for k, v in specs.items()),
            warmup_iterations=0, measured_iterations=len(times_ms),
            latency=LatencyStats(median_ms=pct(50), p90_ms=pct(90), p95_ms=pct(95), mean_ms=sum(s) / len(s), min_ms=s[0], max_ms=s[-1]),
            peak_rss_mb=(ex.get("estimated_inference_peak_memory") or 0) / 2**20 or None,
            notes=f"NPU ran {units.get('NPU', 0)} of {total} operators ({npu:.0%}); others: "
                  + ", ".join(f"{k} {v}" for k, v in units.items() if k != "NPU") + f". Profile: {profile_job.url}",
        )
        (OUT / "aihub").mkdir(parents=True, exist_ok=True)
        (OUT / "aihub" / f"{rec.record_id}.json").write_text(rec.model_dump_json(indent=2) + "\n")
        print(part, summary["parts"][part])
    (OUT / "aihub").mkdir(parents=True, exist_ok=True)
    (OUT / "aihub" / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
