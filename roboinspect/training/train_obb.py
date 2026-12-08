"""Fine-tune YOLO11n-obb on the synthetic conveyor set, on the CPU, with a wall-clock cap; then export ONNX.

    python roboinspect/training/train_obb.py --hours 1.5
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.schemas import ArtifactMeta

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/roboinspect/parts/parts.yaml"
OUT = ROOT / "artifacts/roboinspect"


def main() -> None:
    from ultralytics import YOLO, __version__

    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=1.5)
    ap.add_argument("--imgsz", type=int, default=416)
    ap.add_argument("--export-only", action="store_true", help="skip training; validate and export the existing best.pt")
    a = ap.parse_args()
    if not a.export_only:
        model = YOLO("yolo11n-obb.pt")
        model.train(data=str(DATA), imgsz=a.imgsz, epochs=100, time=a.hours, batch=16, device="cpu", workers=2, seed=2026,
                    project=str(ROOT / "artifacts/_work/roboinspect"), name="obb", exist_ok=True, plots=False, patience=15)
    best = ROOT / "artifacts/_work/roboinspect/obb/weights/best.pt"
    m = YOLO(str(best))
    metrics = m.val(data=str(DATA), imgsz=a.imgsz, device="cpu", plots=False)
    onnx = Path(m.export(format="onnx", imgsz=a.imgsz, simplify=True, device="cpu"))
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / f"parts_obb_{a.imgsz}_fp32.onnx"
    shutil.move(str(onnx), dst)
    meta = ArtifactMeta(model_name="yolo11n-obb-parts", model_version=f"parts-obb-{artifact_io.sha256_path(best)[:8]}", task="obb",
                        format="onnx", precision="fp32", input_shape=[1, 3, a.imgsz, a.imgsz], output_format="raw",
                        class_names=["bracket", "cap", "block"], source_checkpoint="yolo11n-obb.pt fine-tuned on sim data",
                        source_sha256=artifact_io.sha256_path(best), sha256=artifact_io.sha256_path(dst), size_bytes=artifact_io.size_bytes(dst),
                        exporter={"ultralytics": __version__}, license="AGPL-3.0 (Ultralytics YOLO)")
    artifact_io.write_meta(dst, meta)
    res = {"model": dst.name, "dataset": "synthetic Gazebo conveyor images, auto-labelled from true poses",
           "mAP50": round(float(metrics.box.map50), 4), "mAP50-95": round(float(metrics.box.map), 4),
           "per_class_mAP50-95": {n: round(float(v), 4) for n, v in zip(metrics.names.values(), metrics.box.maps)}}
    out = ROOT / "docs/benchmark-results/roboinspect"
    out.mkdir(parents=True, exist_ok=True)
    (out / "accuracy_parts_obb.json").write_text(json.dumps(res, indent=1))
    print(res)


if __name__ == "__main__":
    main()
