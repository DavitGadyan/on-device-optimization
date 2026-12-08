"""Score finished missions against the reference objects and write the AeroScan evaluation + benchmark records.

    python aeroscan/eval/evaluate.py
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
from edge_shared.benchmark.harness import latency_stats, save_record
from edge_shared.device_metrics import device_description
from edge_shared.schemas import BenchmarkRecord

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "aeroscan/data"
OUT = ROOT / "docs/benchmark-results/aeroscan"


def main() -> None:
    ref = json.loads((ROOT / "aeroscan/sim/site/reference_objects.json").read_text())["objects"]
    hw = {**device_description(), **({"device": os.environ["TWIN_DEVICE_NAME"]} if os.environ.get("TWIN_DEVICE_NAME") else {})}
    results = []
    for mf in sorted((DATA / "missions").glob("*.json")):
        m = json.loads(mf.read_text())
        errs, matched = [], set()
        for o in m["inventory"]:
            cand = [(math.hypot(r["n"] - o["n"], r["e"] - o["e"]), i) for i, r in enumerate(ref) if r["class"] == o["class"]]
            if cand:
                d, i = min(cand)
                if d <= 5.0:
                    errs.append(d)
                    matched.add(i)
        crops = [p for p in (DATA / "crops").glob(f"{m['mission']}_*.jpg")]
        crop_bytes = sum(p.stat().st_size for p in crops)
        t = m["timing_ms"]
        flight_s = m["frames"] / 5.0  # 5 Hz camera
        results.append({
            "mission": m["mission"], "camera_delay_s": m["camera_delay_s"], "alt_m": m["alt_m"], "speed_m_s": m["speed_m_s"],
            "objects": m["objects"], "reference_objects": len(ref), "matched": len(matched),
            "recall": round(len(matched) / len(ref), 4) if ref else None,
            "unmatched_objects": m["objects"] - len(errs),
            "geotag_error_m_median": round(float(np.median(errs)), 3) if errs else None,
            "geotag_error_m_p95": round(float(np.percentile(errs, 95)), 3) if errs else None,
            "frame_to_event_ms": t.get("frame_to_event"), "detect_ms": t.get("detect"), "render_ms": t.get("render"),
            "frames": m["frames"], "dropped": m["dropped"], "dropped_rate": round(m["dropped"] / max(1, m["frames"]), 4),
            "sustained_fps": round(m["frames"] / flight_s, 2) if flight_s else None,
            "crop_mb_per_flight_hour": round(crop_bytes / 1e6 / (flight_s / 3600), 1) if flight_s else None,
        })
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation_twin.json").write_text(json.dumps({"reference": "aeroscan/sim/site/reference_objects.json",
                                                         "missions": results}, indent=1))
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    for r in results:
        samples = json.loads((DATA / "missions" / f"{r['mission']}.json").read_text()).get("samples_ms", {}).get("detect", [])
        if not samples:
            continue
        lat = latency_stats(samples)
        save_record(BenchmarkRecord(
            record_id=f"aeroscan_twin_onnxruntime_yolo26n_fp32_640_mission_{r['mission']}_{stamp}", project="aeroscan", kind="sustained",
            is_desktop_twin=True, device=str(hw["device"]), os=str(hw["os"]), os_version=str(hw["os_version"]), runtime="onnxruntime",
            runtime_version="see sidecar", provider="CPUExecutionProvider", threads=2, model_name="yolo26n", model_version="yolo26n-coco",
            precision="fp32", input_desc=f"simulated 960x540 nadir camera at 5 Hz, {r['alt_m']} m, camera delay {r['camera_delay_s']} s",
            warmup_iterations=3, measured_iterations=len(samples), duration_s=r["frames"] / 5.0, latency=lat, throughput=r["sustained_fps"],
            throughput_unit="fps", accuracy={"recall": r["recall"] or 0.0, "geotag_error_m_median": r["geotag_error_m_median"] or 0.0},
            accuracy_dataset="site reference objects (same detector over the site photo)",
            notes="Latency = detector time per camera frame during the flight (all frames of the mission).",
        ), OUT / "twin")
        print(r["mission"], r["camera_delay_s"], r["recall"], r["geotag_error_m_median"], r["frame_to_event_ms"])


if __name__ == "__main__":
    main()
