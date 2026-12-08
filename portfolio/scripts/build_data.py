"""Collect each project's headline numbers from the recorded results. The portfolio page shows nothing else.

    python3 portfolio/scripts/build_data.py
Every value carries the file it came from; a missing file gives `null`, which the page shows as "not yet measured".
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "docs/benchmark-results"


def load(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def newest(pattern: str) -> Path | None:
    files = sorted(glob.glob(str(R / pattern)))
    return Path(files[-1]) if files else None


def metric(value, source: Path | None, unit: str = "", label: str = "") -> dict:
    return {"value": value, "unit": unit, "label": label, "source": rel(source) if source and value is not None else None}


def main() -> None:
    out: dict = {"projects": {}}
    # PocketVision
    acc = {s: R / f"accuracy/yolo26n_640_{s}.tflite.json" for s in ("fp32", "int8")}
    a32, a8 = load(acc["fp32"]), load(acc["int8"])
    out["projects"]["pocketvision"] = {
        "map_fp32": metric(a32 and a32["metrics"]["mAP50-95"], acc["fp32"], "", "mAP50-95, LiteRT FP32"),
        "map_int8": metric(a8 and a8["metrics"]["mAP50-95"], acc["int8"], "", "mAP50-95, LiteRT INT8"),
        "size_int8_mb": metric(round(side8["size_bytes"] / 1e6, 2) if (side8 := load(ROOT / "artifacts/yolo26n_640_int8.tflite.meta.json")) else None,
                               ROOT / "artifacts/yolo26n_640_int8.tflite.meta.json", "MB", "INT8 model size"),
        "device": metric(None, None, "ms", "Phone inference (needs a physical phone)"),
    }
    # SentinelEdge
    e2e = newest("sentineledge/twin/*aisle-3*end_to_end*.json")
    m416 = newest("sentineledge/twin/*416_model_only*.json")
    acc416 = R / "accuracy/yolo26n_416_fp32.onnx.json"
    out["projects"]["sentineledge"] = {
        "e2e_ms": metric(load(e2e)["latency"]["median_ms"] if e2e else None, e2e, "ms", "frame, ingest to rules, 2 streams (twin)"),
        "model_ms": metric(load(m416)["latency"]["median_ms"] if m416 else None, m416, "ms", "YOLO26n 416 px model-only (twin)"),
        "map_416": metric((load(acc416) or {}).get("metrics", {}).get("mAP50-95"), acc416, "", "mAP50-95 at 416 px"),
        "jetson": metric(None, None, "ms", "Jetson Orin Nano TensorRT"),
    }
    # EdgeVoice
    ev_path = R / "edgevoice/evaluation_twin.json"
    ev = load(ev_path)
    r8 = ev and ev["results"].get("int8")
    out["projects"]["edgevoice"] = {
        "wer_int8": metric(r8 and r8["clean"]["wer"], ev_path, "", "WER, LibriSpeech test-clean (INT8)"),
        "rtf_int8": metric(r8 and r8["clean"]["rtf_median"], ev_path, "", "real-time factor (INT8, twin)"),
        "intent": metric(r8 and r8["commands"]["intent_accuracy"], ev_path, "", "command accuracy"),
        "npu": metric(None, None, "ms", "Snapdragon NPU (AI Hub)"),
    }
    aih = sorted(glob.glob(str(R / "edgevoice/aihub/*encoder*.json")))
    if aih:
        r = load(Path(aih[-1]))
        out["projects"]["edgevoice"]["npu"] = metric(r["latency"]["median_ms"], Path(aih[-1]), "ms", "Whisper encoder, Galaxy S24 NPU (AI Hub)")
    # LocalPilot
    lp_path = R / "localpilot/evaluation_twin.json"
    lp = load(lp_path)
    out["projects"]["localpilot"] = {
        "recall4": metric(lp and lp["retrieval_recall_at_4"], lp_path, "", "right page in top 4"),
        "answer": metric(lp and lp["answer_accuracy"], lp_path, "", "answers correct"),
        "abstain": metric(lp and lp["abstain_accuracy"], lp_path, "", "says not found when it should"),
        "cite": metric(lp and lp["citation_accuracy"], lp_path, "", "answers citing the right page"),
        "answer_s": metric(lp and lp["total_ms_median"] and round(lp["total_ms_median"] / 1000, 1), lp_path, "s", "answer time, median (twin CPU)"),
        "tps": metric(lp and lp["model_only"]["gen_tps_median"], lp_path, "tokens/s", "generation, CPU (twin)"),
    }
    # RoboInspect
    ri_acc = R / "roboinspect/accuracy_parts_obb.json"
    ri_ev = R / "roboinspect/evaluation_twin.json"
    out["projects"]["roboinspect"] = {
        "map": metric((load(ri_acc) or {}).get("mAP50-95"), ri_acc, "", "parts OBB mAP50-95 (synthetic val)"),
        "pos_err": metric((load(ri_ev) or {}).get("position_error_mm_median"), ri_ev, "mm", "pick-point error, median"),
        "c2m": metric((load(ri_ev) or {}).get("receive_to_message_ms_median"), ri_ev, "ms", "image received to pose published"),
    }
    # AeroScan
    as_ev = R / "aeroscan/evaluation_twin.json"
    ms = (load(as_ev) or {}).get("missions", [])
    zero = next((m for m in ms if m["camera_delay_s"] == 0), None)
    out["projects"]["aeroscan"] = {
        "geotag": metric(zero and zero["geotag_error_m_median"], as_ev, "m", "geotag error, median (synced camera)"),
        "recall": metric(zero and zero["recall"], as_ev, "", "objects found vs reference (twin)"),
        "f2e": metric(zero and zero["frame_to_event_ms"] and zero["frame_to_event_ms"]["median"], as_ev, "ms", "frame to stored event"),
    }
    # Device rows are shown apart from development-machine (twin) rows on the page.
    out["device_keys"] = {"pocketvision": ["device"], "sentineledge": ["jetson"], "edgevoice": ["npu"]}
    media = ROOT / "portfolio/public/media"
    out["media"] = {k: (media / f"{k}.mp4").exists() and (media / f"{k}.png").exists() for k in out["projects"]}
    (ROOT / "portfolio/src/data.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1)[:1500])


if __name__ == "__main__":
    main()
