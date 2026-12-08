"""Export a YOLO checkpoint to every deployment format, with sidecars.

    python foundation/model-training/export/export_models.py --imgsz 640
    python foundation/model-training/export/export_models.py --imgsz 320 416 640 --formats tflite

Produces under ``artifacts/``:

    <model>_<imgsz>_fp32.onnx            ONNX Runtime (twins, QNN, TensorRT source)
    <model>_<imgsz>_fp32.tflite          LiteRT float32
    <model>_<imgsz>_fp16.tflite          LiteRT float16 weights
    <model>_<imgsz>_int8.tflite          LiteRT INT8, calibrated on coco_calib300
    <model>_<imgsz>_fp32_ncnn_model/     NCNN (Raspberry Pi 4)

TensorRT engines are not built here: they are tied to the target GPU and
TensorRT version, so ``sentineledge/deploy/jetson`` builds them on the device
from the ONNX file.
"""

from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import os
import shutil
import traceback
from pathlib import Path

import cv2
import numpy as np
from edge_shared import artifact as artifact_io
from edge_shared.adapter import create_adapter
from edge_shared.preprocessing import preprocess_bgr
from edge_shared.schemas import ArtifactMeta

ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = ROOT / "artifacts"
WORK = ARTIFACTS / "_work"
CALIB_YAML = ROOT / "foundation/model-training/datasets/cache/coco/coco_calib300.yaml"
LICENSE = "AGPL-3.0 (Ultralytics YOLO, COCO-pretrained). Review before redistributing weights."
PROBE_IMAGE_URL = "https://ultralytics.com/images/bus.jpg"


def versions(*packages: str) -> dict[str, str]:
    found = {}
    for name in packages:
        try:
            found[name] = md.version(name)
        except md.PackageNotFoundError:
            pass
    return found


def probe_image() -> np.ndarray:
    path = WORK / "probe.jpg"
    if not path.exists():
        import urllib.request

        urllib.request.urlretrieve(PROBE_IMAGE_URL, path)
    return cv2.imread(str(path))


def introspect(path: Path, fmt: str, imgsz: int) -> dict:
    """Read real I/O details from the exported file rather than assuming them."""
    if fmt == "onnx":
        import onnxruntime as ort

        sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp, out = sess.get_inputs()[0], sess.get_outputs()[0]
        return {"input_shape": list(inp.shape), "layout": "NCHW", "input_dtype": "float32", "output_shape": list(out.shape)}
    if fmt == "tflite":
        from ai_edge_litert.interpreter import Interpreter

        interp = Interpreter(model_path=str(path))
        interp.allocate_tensors()
        inp = interp.get_input_details()[0]
        out = max(interp.get_output_details(), key=lambda d: int(np.prod(d["shape"])))
        return {
            "input_shape": [int(v) for v in inp["shape"]],
            "layout": "NHWC" if inp["shape"][-1] == 3 else "NCHW",
            "input_dtype": np.dtype(inp["dtype"]).name,
            "output_shape": [int(v) for v in out["shape"]],
        }
    return {"input_shape": [1, 3, imgsz, imgsz], "layout": "NCHW", "input_dtype": "float32", "output_shape": None}


def head_layout(output_shape: list[int] | None, num_classes: int, end2end: bool) -> str:
    if output_shape and len(output_shape) == 3 and 6 in output_shape[1:] and (4 + num_classes) not in output_shape[1:]:
        return "e2e"
    if output_shape and (4 + num_classes) in output_shape[1:]:
        return "raw"
    return "e2e" if end2end else "raw"


def detect_normalized_boxes(artifact: Path, meta: ArtifactMeta) -> bool:
    """Run one real image and check whether box coordinates come out in 0..1."""
    artifact_io.write_meta(artifact, meta)
    adapter = create_adapter(artifact)
    adapter.load_model(artifact, {"verify": False})
    try:
        h, w = adapter.input_hw()
        tensor, _ = preprocess_bgr(probe_image(), w, h, meta.layout, meta.input_dtype, adapter.input_quant)
        out = adapter.infer(tensor)
        if adapter.output_quant:
            out = (out.astype(np.float32) - adapter.output_quant[1]) * adapter.output_quant[0]
    finally:
        adapter.close()
    pred = out[0]
    if meta.output_format == "e2e":
        boxes = pred[pred[:, 4] > 0.25][:, :4]
    else:
        pred = pred.T if pred.shape[0] < pred.shape[1] else pred
        boxes = pred[pred[:, 4:].max(axis=1) > 0.25][:, :4]
    if boxes.size == 0:
        raise RuntimeError(f"{artifact.name}: no detections on the probe image; export is broken")
    return bool(np.abs(boxes).max() <= 2.0)


def cast_weights_to_fp16(src: Path, dst: Path) -> None:
    """Derive a float16-weight LiteRT model from the fp32 one.

    The litert-torch export path has no float16 switch, so the weights of the fp32 flatbuffer are cast with the
    quantizer's float-casting algorithm. Activations and graph I/O stay float32; a Dequantize op feeds each weight.
    """
    from ai_edge_quantizer import qtyping, quantizer, recipe

    qt = quantizer.Quantizer(str(src))
    ops = qtyping.TFLOperationName
    for op in (ops.CONV_2D, ops.DEPTHWISE_CONV_2D, ops.CONV_2D_TRANSPOSE, ops.FULLY_CONNECTED):
        qt.add_weight_only_config(regex=".*", operation_name=op, num_bits=16,
                                  algorithm_key=recipe.AlgorithmName.FLOAT_CASTING)
    if dst.exists():
        dst.unlink()
    qt.quantize().export_model(str(dst), overwrite=True)


def finalize(src: Path, name: str, fmt: str, precision: str, imgsz: int, ctx: dict, calibration: dict | None = None) -> dict:
    dst = ARTIFACTS / name
    if dst.exists():
        shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
    shutil.move(str(src), str(dst))
    io = introspect(dst, fmt, imgsz)
    meta = ArtifactMeta(
        model_name=ctx["stem"],
        model_version=ctx["model_version"],
        task="detect",
        format=fmt,
        precision=precision,
        input_shape=io["input_shape"],
        layout=io["layout"],
        input_dtype=io["input_dtype"],
        output_format=head_layout(io["output_shape"], len(ctx["names"]), ctx["end2end"]),
        class_names=ctx["names"],
        source_checkpoint=ctx["checkpoint"],
        source_sha256=ctx["source_sha256"],
        sha256=artifact_io.sha256_path(dst),
        size_bytes=artifact_io.size_bytes(dst),
        exporter=versions("ultralytics", "torch", "onnx", "onnxslim", "onnxruntime",
                          "litert-torch", "ai-edge-litert", "ai-edge-quantizer", "ncnn", "pnnx"),
        calibration=calibration,
        license=LICENSE,
    )
    meta.boxes_normalized = detect_normalized_boxes(dst, meta)
    artifact_io.write_meta(dst, meta)
    print(f"  ok  {name}  {meta.size_bytes / 1e6:.2f} MB  in={meta.input_shape} {meta.layout} {meta.input_dtype}"
          f"  head={meta.output_format}  normalized_boxes={meta.boxes_normalized}")
    return {"artifact": name, **json.loads(meta.model_dump_json())}


def export_variants(checkpoint: str, imgsz: int, formats: list[str]) -> tuple[list[dict], list[dict]]:
    from ultralytics import YOLO

    WORK.mkdir(parents=True, exist_ok=True)
    os.chdir(WORK)
    base = YOLO(checkpoint)
    ckpt_path = Path(base.ckpt_path)
    source_sha = artifact_io.sha256_path(ckpt_path)
    stem = ckpt_path.stem
    ctx = {
        "stem": stem,
        "checkpoint": ckpt_path.name,
        "source_sha256": source_sha,
        "model_version": f"{stem}-coco-{source_sha[:8]}",
        "names": [base.names[i] for i in sorted(base.names)],
        "end2end": bool(getattr(base.model.model[-1], "end2end", False)),
    }
    prefix = f"{stem}_{imgsz}"
    done: list[dict] = []
    failed: list[dict] = []

    def attempt(label: str, fn) -> None:
        print(f"[{prefix}] {label}")
        try:
            fn()
        except Exception as exc:  # keep going; a failed variant is reported, never faked
            traceback.print_exc()
            failed.append({"artifact": f"{prefix}_{label}", "error": f"{type(exc).__name__}: {exc}"})

    if "onnx" in formats:
        def onnx_fp32():
            out = YOLO(ckpt_path).export(format="onnx", imgsz=imgsz, simplify=True, device="cpu")
            done.append(finalize(Path(out), f"{prefix}_fp32.onnx", "onnx", "fp32", imgsz, ctx))
        attempt("fp32.onnx", onnx_fp32)

    if "tflite" in formats:
        def tflite_float():
            out = Path(YOLO(ckpt_path).export(format="tflite", imgsz=imgsz, device="cpu"))
            done.append(finalize(out, f"{prefix}_fp32.tflite", "tflite", "fp32", imgsz, ctx))
        attempt("fp32.tflite", tflite_float)

        def tflite_int8():
            if not CALIB_YAML.exists():
                raise FileNotFoundError(f"{CALIB_YAML} missing; run foundation/model-training/datasets/prepare_coco_subset.py")
            out = Path(YOLO(ckpt_path).export(format="tflite", imgsz=imgsz, int8=True, data=str(CALIB_YAML),
                                              fraction=1.0, device="cpu"))
            calibration = {"dataset": "coco_calib300 (COCO val2017 subset, disjoint from eval)", "images": 300,
                           "method": "static post-training quantization, ai-edge-quantizer static_wi8_ai8; "
                                     "graph input/output and detection head kept float32"}
            done.append(finalize(out, f"{prefix}_int8.tflite", "tflite", "int8", imgsz, ctx, calibration))
        attempt("int8.tflite", tflite_int8)

    if "tflite" in formats or "tflite-fp16" in formats:
        def tflite_fp16():
            src = ARTIFACTS / f"{prefix}_fp32.tflite"
            if not src.exists():
                raise FileNotFoundError(f"{src.name} missing; export the fp32 LiteRT artifact first")
            out = WORK / f"{prefix}_float16.tflite"
            cast_weights_to_fp16(src, out)
            done.append(finalize(out, f"{prefix}_fp16.tflite", "tflite", "fp16", imgsz, ctx))
        attempt("fp16.tflite", tflite_fp16)

    if "ncnn" in formats:
        def ncnn_fp32():
            out = YOLO(ckpt_path).export(format="ncnn", imgsz=imgsz, half=False, device="cpu")
            done.append(finalize(Path(out), f"{prefix}_fp32_ncnn_model", "ncnn", "fp32", imgsz, ctx))
        attempt("fp32_ncnn_model", ncnn_fp32)

    return done, failed


def update_manifest(done: list[dict], failed: list[dict]) -> None:
    path = ARTIFACTS / "manifest.json"
    manifest = json.loads(path.read_text()) if path.exists() else {"artifacts": {}, "failed": {}}
    for item in done:
        manifest["artifacts"][item["artifact"]] = item
        manifest["failed"].pop(item["artifact"], None)
    for item in failed:
        manifest["failed"][item["artifact"]] = item
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--checkpoint", default="yolo26n.pt", help="Ultralytics checkpoint name or path")
    p.add_argument("--imgsz", type=int, nargs="+", default=[640])
    p.add_argument("--formats", nargs="+", default=["onnx", "tflite", "ncnn"], choices=["onnx", "tflite", "tflite-fp16", "ncnn"])
    args = p.parse_args()

    all_done, all_failed = [], []
    for imgsz in args.imgsz:
        done, failed = export_variants(args.checkpoint, imgsz, args.formats)
        all_done += done
        all_failed += failed
    update_manifest(all_done, all_failed)
    print(f"\nexported {len(all_done)} artifacts, {len(all_failed)} failed")
    for item in all_failed:
        print(f"  FAILED {item['artifact']}: {item['error']}")
    return 1 if all_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
