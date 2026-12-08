"""Export Whisper tiny.en to ONNX for on-device ASR, plus everything the apps need to run it without Python.

    python edgevoice/models/export_whisper.py

Writes to artifacts/edgevoice/:
    whisper_tiny_en_encoder_{fp32,int8}.onnx    log-mel (1, 80, 3000) -> hidden states (1, 1500, 384)
    whisper_tiny_en_decoder_{fp32,int8}.onnx    tokens + hidden states -> logits (no KV cache: one graph, simple
                                                 to port and to place on an NPU; commands are short)
    silero_vad.onnx                              Silero VAD v5 (MIT), 512-sample frames at 16 kHz
    whisper_tokenizer.json                       id -> bytes table and the special token ids (byte-level BPE decode)
    mel_filters_80x201.npy / .json               the mel filterbank, so Kotlin computes identical features
Each model gets a sidecar with sha256, source revision and licence.
"""

from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path

import numpy as np
from edge_shared import artifact as artifact_io
from edge_shared.schemas import ArtifactMeta

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts/edgevoice"
MODEL_ID = "openai/whisper-tiny.en"
VAD_URL = "https://github.com/snakers4/silero-vad/raw/v5.1.2/src/silero_vad/data/silero_vad.onnx"


def sidecar(path: Path, *, name: str, version: str, precision: str, input_shape: list[int], source: str, license: str,
            exporter: dict, task: str = "asr") -> None:
    meta = ArtifactMeta(
        model_name=name, model_version=version, task=task, format="onnx", precision=precision, input_shape=input_shape,
        layout="NCHW" if task == "asr" else "NHWC", input_dtype="float32", output_format=None, class_names=[],
        source_checkpoint=source, source_sha256=None, sha256=artifact_io.sha256_path(path),
        size_bytes=artifact_io.size_bytes(path), exporter=exporter, calibration=None, license=license,
    )
    artifact_io.write_meta(path, meta)
    print(f"  ok  {path.name}  {meta.size_bytes / 1e6:.2f} MB")


def main() -> None:
    import onnxruntime as ort
    import optimum
    import transformers
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import WhisperFeatureExtractor, WhisperTokenizer

    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / "_optimum"
    subprocess.run(["optimum-cli", "export", "onnx", "--model", MODEL_ID, "--task", "automatic-speech-recognition",
                    "--no-post-process", str(work)], check=True)
    from huggingface_hub import model_info
    revision = model_info(MODEL_ID).sha
    version = f"whisper-tiny.en-{revision[:8]}"
    exporter = {"transformers": transformers.__version__, "optimum": optimum.__version__ if hasattr(optimum, "__version__") else "?",
                "onnxruntime": ort.__version__}

    for part, src in (("encoder", "encoder_model.onnx"), ("decoder", "decoder_model.onnx")):
        fp32 = OUT / f"whisper_tiny_en_{part}_fp32.onnx"
        fp32.write_bytes((work / src).read_bytes())
        shape = [1, 80, 3000] if part == "encoder" else [1, 448]
        sidecar(fp32, name=f"whisper-tiny.en-{part}", version=version, precision="fp32", input_shape=shape,
                source=f"{MODEL_ID}@{revision}", license="MIT (OpenAI Whisper)", exporter=exporter)
        int8 = OUT / f"whisper_tiny_en_{part}_int8.onnx"
        # Dynamic INT8: weights int8, activations quantised at run time. No calibration set needed.
        # MatMul, Gemm, Gather only: ONNX Runtime for Android has no ConvInteger kernel, so quantised Conv would not load on a phone.
        quantize_dynamic(str(fp32), str(int8), weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul", "Gemm", "Gather"])
        sidecar(int8, name=f"whisper-tiny.en-{part}", version=version, precision="int8", input_shape=shape,
                source=f"{MODEL_ID}@{revision}", license="MIT (OpenAI Whisper)",
                exporter={**exporter, "quantization": "onnxruntime quantize_dynamic, QInt8 weights, MatMul, Gemm and Gather only"})

    vad = OUT / "silero_vad.onnx"
    urllib.request.urlretrieve(VAD_URL, vad)
    sidecar(vad, name="silero-vad", version="v5.1.2", precision="fp32", input_shape=[1, 512], source=VAD_URL,
            license="MIT (Silero VAD)", exporter={"source": "upstream release asset"}, task="vad")

    tok = WhisperTokenizer.from_pretrained(MODEL_ID, revision=revision)
    byte_decoder = tok.byte_decoder  # byte-level BPE: each vocab char maps to one byte
    vocab = tok.get_vocab()
    table = [""] * (max(vocab.values()) + 1)
    for token, idx in vocab.items():
        try:
            table[idx] = bytes(byte_decoder[c] for c in token).hex()
        except KeyError:
            table[idx] = ""  # special tokens: never printed
    gen = json.loads((work / "generation_config.json").read_text()) if (work / "generation_config.json").exists() else {}
    special = {
        "sot": tok.convert_tokens_to_ids("<|startoftranscript|>"),
        "eot": tok.convert_tokens_to_ids("<|endoftext|>"),
        "no_timestamps": tok.convert_tokens_to_ids("<|notimestamps|>"),
        "first_timestamp": tok.convert_tokens_to_ids("<|0.00|>"),
        "suppress": gen.get("suppress_tokens", []),
        "begin_suppress": gen.get("begin_suppress_tokens", []),
    }
    (OUT / "whisper_tokenizer.json").write_text(json.dumps({"model": MODEL_ID, "revision": revision, "special": special,
                                                            "bytes_hex": table}))
    fe = WhisperFeatureExtractor.from_pretrained(MODEL_ID, revision=revision)
    filters = np.asarray(fe.mel_filters, dtype=np.float32).T  # (80, 201)
    np.save(OUT / "mel_filters_80x201.npy", filters)
    (OUT / "mel_filters_80x201.json").write_text(json.dumps({"shape": list(filters.shape), "data": filters.ravel().round(8).tolist()}))
    print("revision", revision)


if __name__ == "__main__":
    main()
