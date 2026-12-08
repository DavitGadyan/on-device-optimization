"""Model artifact sidecars: metadata plus checksum, written at export time."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .schemas import ArtifactMeta


def sha256_path(path: str | Path) -> str:
    """Checksum of a file, or of every file in a directory (NCNN model dirs)."""
    p = Path(path)
    digest = hashlib.sha256()
    files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file() and not f.name.endswith(".meta.json"))
    for f in files:
        if p.is_dir():
            digest.update(f.relative_to(p).as_posix().encode())
        with f.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
    return digest.hexdigest()


def size_bytes(path: str | Path) -> int:
    p = Path(path)
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file() and not f.name.endswith(".meta.json"))


def meta_path(artifact: str | Path) -> Path:
    p = Path(artifact)
    return p / "artifact.meta.json" if p.is_dir() else p.with_name(p.name + ".meta.json")


def write_meta(artifact: str | Path, meta: ArtifactMeta) -> Path:
    path = meta_path(artifact)
    path.write_text(meta.model_dump_json(indent=2) + "\n")
    return path


def load_meta(artifact: str | Path) -> ArtifactMeta:
    path = meta_path(artifact)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing. Every artifact needs its sidecar; re-run the export pipeline."
        )
    return ArtifactMeta.model_validate_json(path.read_text())


def verify(artifact: str | Path) -> ArtifactMeta:
    """Load the sidecar and fail loudly if the artifact no longer matches it."""
    meta = load_meta(artifact)
    actual = sha256_path(artifact)
    if actual != meta.sha256:
        raise ValueError(f"checksum mismatch for {artifact}: sidecar {meta.sha256[:12]}, file {actual[:12]}")
    return meta
