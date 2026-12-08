"""Output parity: every exported artifact against the PyTorch reference.

The same letterboxed tensor (from ``edge_shared.preprocessing``) is fed to the
PyTorch model and to each artifact through its runtime adapter, and the
decoded detections are compared. This checks the export *and* the shared
pre/postprocessing that the apps use, on a fixed list of images.

    python foundation/model-training/export/validate_exports.py            # all artifacts
    python foundation/model-training/export/validate_exports.py --images 40

Exit code is non-zero if any artifact misses its threshold.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from edge_shared import artifact as artifact_io
from edge_shared.adapter import create_adapter
from edge_shared.postprocessing import decode_detections, iou_one_to_many
from edge_shared.preprocessing import preprocess_bgr
from edge_shared.schemas import Detection

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts"
COCO = ROOT / "foundation/model-training/datasets/cache/coco"
REPORT = ROOT / "docs/benchmark-results/parity/parity.json"

# Minimum share of reference detections that must be reproduced (same class,
# IoU >= 0.5), and the minimum mean IoU of the matched pairs.
THRESHOLDS = {"fp32": (0.97, 0.95), "fp16": (0.97, 0.95), "int8": (0.80, 0.85)}
CONF = 0.25


def match(reference: list[Detection], candidate: list[Detection]) -> tuple[int, list[float], list[float]]:
    """Greedy one-to-one matching by class and IoU."""
    unused = list(range(len(candidate)))
    ious, conf_diffs = [], []
    for ref in reference:
        pool = [i for i in unused if candidate[i].class_id == ref.class_id]
        if not pool:
            continue
        boxes = np.array([[candidate[i].x1, candidate[i].y1, candidate[i].x2, candidate[i].y2] for i in pool], np.float32)
        overlaps = iou_one_to_many(np.array([ref.x1, ref.y1, ref.x2, ref.y2], np.float32), boxes)
        best = int(overlaps.argmax())
        if overlaps[best] >= 0.5:
            ious.append(float(overlaps[best]))
            conf_diffs.append(abs(candidate[pool[best]].confidence - ref.confidence))
            unused.remove(pool[best])
    return len(ious), ious, conf_diffs


class TorchReference:
    def __init__(self, checkpoint: Path) -> None:
        import torch
        from ultralytics import YOLO

        self.torch = torch
        yolo = YOLO(str(checkpoint))
        self.model = yolo.model.eval().float()
        self.names = [yolo.names[i] for i in sorted(yolo.names)]

    def detect(self, bgr: np.ndarray, imgsz: int, output_format: str) -> list[Detection]:
        """Run the reference with the same head the artifact was exported with.

        End-to-end checkpoints can emit either the NMS-free head or the classic
        one; comparing an artifact against the other head would measure the
        head difference, not the export.
        """
        head = self.model.model[-1]
        if hasattr(head, "end2end"):
            head.end2end = output_format == "e2e"
        tensor, info = preprocess_bgr(bgr, imgsz, imgsz, "NCHW", "float32")
        with self.torch.no_grad():
            out = self.model(self.torch.from_numpy(tensor))
        out = out[0] if isinstance(out, (list, tuple)) else out
        return decode_detections(out.numpy(), info, self.names, output_format, conf_threshold=CONF)


def validate(artifact: Path, reference: TorchReference, images: list[Path]) -> dict:
    meta = artifact_io.verify(artifact)
    adapter = create_adapter(artifact)
    adapter.load_model(artifact)
    h, _ = adapter.input_hw()
    total_ref = total_cand = matched = 0
    ious: list[float] = []
    conf_diffs: list[float] = []
    try:
        for path in images:
            bgr = cv2.imread(str(path))
            ref = reference.detect(bgr, h, meta.output_format or "e2e")
            cand = adapter.detect(bgr, conf=CONF).detections
            n, i, c = match(ref, cand)
            total_ref += len(ref)
            total_cand += len(cand)
            matched += n
            ious += i
            conf_diffs += c
    finally:
        adapter.close()
    recall = matched / total_ref if total_ref else 0.0
    mean_iou = float(np.mean(ious)) if ious else 0.0
    min_recall, min_iou = THRESHOLDS[meta.precision]
    return {
        "artifact": artifact.name,
        "sha256": meta.sha256,
        "precision": meta.precision,
        "format": meta.format,
        "images": len(images),
        "reference_detections": total_ref,
        "artifact_detections": total_cand,
        "matched": matched,
        "match_recall": round(recall, 4),
        "mean_iou": round(mean_iou, 4),
        "max_confidence_diff": round(max(conf_diffs), 4) if conf_diffs else None,
        "threshold_recall": min_recall,
        "threshold_iou": min_iou,
        "passed": bool(total_ref > 0 and recall >= min_recall and mean_iou >= min_iou),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("artifacts", nargs="*", type=Path, help="default: everything in artifacts/manifest.json")
    p.add_argument("--images", type=int, default=25, help="how many eval images to compare on")
    args = p.parse_args()

    manifest = json.loads((ARTIFACTS / "manifest.json").read_text())
    targets = args.artifacts or [ARTIFACTS / name for name in sorted(manifest["artifacts"])]
    stems = (ROOT / "foundation/model-training/datasets/coco_eval500.txt").read_text().split()[: args.images]
    images = [COCO / "images/val2017" / f"{s}.jpg" for s in stems]

    references: dict[str, TorchReference] = {}
    results = []
    for artifact in targets:
        meta = artifact_io.load_meta(artifact)
        if meta.source_checkpoint not in references:
            references[meta.source_checkpoint] = TorchReference(ARTIFACTS / "_work" / meta.source_checkpoint)
        result = validate(artifact, references[meta.source_checkpoint], images)
        results.append(result)
        flag = "PASS" if result["passed"] else "FAIL"
        print(f"{flag}  {result['artifact']:<40} recall={result['match_recall']:.3f} "
              f"iou={result['mean_iou']:.3f} dconf={result['max_confidence_diff']} "
              f"({result['matched']}/{result['reference_detections']})")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    # Merge by artifact: validating a subset must not drop the results of artifacts validated earlier.
    previous = json.loads(REPORT.read_text())["results"] if REPORT.exists() else []
    merged = {r["artifact"]: r for r in previous}
    merged.update({r["artifact"]: r for r in results})
    REPORT.write_text(json.dumps({"conf_threshold": CONF, "results": sorted(merged.values(), key=lambda r: r["artifact"])},
                                 indent=2) + "\n")
    print(f"report: {REPORT.relative_to(ROOT)}")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
