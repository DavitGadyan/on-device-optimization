"""Download the local models once, pin their revisions, and write sidecars with checksums.

    python localpilot/models/fetch_models.py

After this the API runs with no network (HF_HUB_OFFLINE=1).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from edge_shared import artifact as artifact_io
from edge_shared.schemas import ArtifactMeta
from huggingface_hub import HfApi, hf_hub_download, snapshot_download

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts/localpilot"

LLM = ("Qwen/Qwen2.5-1.5B-Instruct-GGUF", "qwen2.5-1.5b-instruct-q4_k_m.gguf", "Apache-2.0 (Qwen2.5)")
EMB = ("BAAI/bge-small-en-v1.5", "MIT (BAAI bge)")
ASR = ("Systran/faster-whisper-tiny.en", "MIT (OpenAI Whisper, CTranslate2 conversion)")


def sidecar(path: Path, *, name: str, task: str, fmt: str, precision: str, source: str, license: str, shape: list[int]) -> None:
    meta = ArtifactMeta(model_name=name, model_version=source.split("@")[-1][:12], task=task, format=fmt, precision=precision,
                        input_shape=shape, source_checkpoint=source, sha256=artifact_io.sha256_path(path),
                        size_bytes=artifact_io.size_bytes(path), exporter={"source": "huggingface_hub download"}, license=license)
    artifact_io.write_meta(path, meta)
    print(f"  ok  {path.relative_to(ROOT)}  {meta.size_bytes / 1e6:.1f} MB  {source}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    repo, file, lic = LLM
    rev = api.model_info(repo).sha
    src = hf_hub_download(repo, file, revision=rev)
    dst = OUT / file
    shutil.copyfile(src, dst)
    sidecar(dst, name="qwen2.5-1.5b-instruct", task="llm", fmt="gguf", precision="mixed", source=f"{repo}/{file}@{rev}",
            license=lic, shape=[1, 4096])

    repo, lic = EMB
    rev = api.model_info(repo).sha
    d = Path(snapshot_download(repo, revision=rev, allow_patterns=["onnx/model.onnx", "tokenizer.json", "config.json"]))
    emb_dir = OUT / "bge-small-en-v1.5"
    emb_dir.mkdir(exist_ok=True)
    shutil.copyfile(d / "onnx/model.onnx", emb_dir / "model.onnx")
    shutil.copyfile(d / "tokenizer.json", emb_dir / "tokenizer.json")
    sidecar(emb_dir / "model.onnx", name="bge-small-en-v1.5", task="embedding", fmt="onnx", precision="fp32",
            source=f"{repo}@{rev}", license=lic, shape=[1, 512])

    repo, lic = ASR
    rev = api.model_info(repo).sha
    d = Path(snapshot_download(repo, revision=rev))
    asr_dir = OUT / "faster-whisper-tiny.en"
    if asr_dir.exists():
        shutil.rmtree(asr_dir)
    shutil.copytree(d, asr_dir, ignore=shutil.ignore_patterns(".*"))
    print(f"  ok  {asr_dir.relative_to(ROOT)}  {repo}@{rev}")
    (asr_dir / "SOURCE").write_text(f"{repo}@{rev}\n{lic}\n")


if __name__ == "__main__":
    main()
