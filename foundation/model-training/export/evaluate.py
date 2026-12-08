"""mAP of every exported artifact on the frozen ``coco_eval500`` split.

Uses the Ultralytics validator so all formats are scored by the same code and
settings. One ``AccuracyRecord`` JSON is written per artifact.

    python foundation/model-training/export/evaluate.py
"""

from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import platform
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.schemas import AccuracyRecord

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts"
EVAL_YAML = ROOT / "foundation/model-training/datasets/cache/coco/coco_eval500.yaml"
OUT = ROOT / "docs/benchmark-results/accuracy"


def evaluate(target: Path, imgsz: int) -> dict[str, float]:
    from ultralytics import YOLO

    metrics = YOLO(str(target), task="detect").val(
        data=str(EVAL_YAML), imgsz=imgsz, batch=1, device="cpu", plots=False, verbose=False,
        project=str(ARTIFACTS / "_work" / "val"), name=target.stem, exist_ok=True,
    )
    return {
        "mAP50": round(float(metrics.box.map50), 4),
        "mAP50-95": round(float(metrics.box.map), 4),
        "precision": round(float(metrics.box.mp), 4),
        "recall": round(float(metrics.box.mr), 4),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("artifacts", nargs="*", type=Path)
    p.add_argument("--with-reference", action="store_true", help="also score the PyTorch checkpoint")
    args = p.parse_args()

    manifest = json.loads((ARTIFACTS / "manifest.json").read_text())
    targets = args.artifacts or [ARTIFACTS / name for name in sorted(manifest["artifacts"])]
    evaluator = {"ultralytics": md.version("ultralytics"), "torch": md.version("torch")}
    host = f"{platform.processor() or platform.machine()} (export container, CPU)"
    images = len((ROOT / "foundation/model-training/datasets/coco_eval500.txt").read_text().split())
    OUT.mkdir(parents=True, exist_ok=True)

    for target in targets:
        meta = artifact_io.verify(target)
        imgsz = max(meta.input_shape[1:])
        metrics = evaluate(target, imgsz)
        record = AccuracyRecord(
            artifact=target.name, artifact_sha256=meta.sha256, model_name=meta.model_name,
            model_version=meta.model_version, format=meta.format, precision=meta.precision, imgsz=imgsz,
            dataset="coco_eval500 (frozen COCO val2017 subset)", dataset_images=images, metrics=metrics,
            evaluator=evaluator, evaluated_on=host,
        )
        (OUT / f"{target.name}.json").write_text(record.model_dump_json(indent=2) + "\n")
        print(f"{target.name:<40} mAP50={metrics['mAP50']:.4f}  mAP50-95={metrics['mAP50-95']:.4f}")

    if args.with_reference:
        seen = set()
        for target in targets:
            meta = artifact_io.load_meta(target)
            imgsz = max(meta.input_shape[1:])
            key = (meta.source_checkpoint, imgsz)
            if key in seen:
                continue
            seen.add(key)
            ckpt = ARTIFACTS / "_work" / meta.source_checkpoint
            metrics = evaluate(ckpt, imgsz)
            name = f"{meta.model_name}_{imgsz}_reference.pt"
            record = AccuracyRecord(
                artifact=name, artifact_sha256=meta.source_sha256 or "", model_name=meta.model_name,
                model_version=meta.model_version, format="pt", precision="fp32", imgsz=imgsz,
                dataset="coco_eval500 (frozen COCO val2017 subset)", dataset_images=images, metrics=metrics,
                evaluator=evaluator, evaluated_on=host,
            )
            (OUT / f"{name}.json").write_text(record.model_dump_json(indent=2) + "\n")
            print(f"{name:<40} mAP50={metrics['mAP50']:.4f}  mAP50-95={metrics['mAP50-95']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
