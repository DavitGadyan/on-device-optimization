"""Build the frozen COCO val2017 subsets used for calibration and evaluation.

Two disjoint image lists are committed to the repo so every exported variant
is calibrated and scored on exactly the same data:

* ``coco_eval500.txt``  - 500 images, accuracy evaluation only
* ``coco_calib300.txt`` - 300 images, INT8 calibration only

Images and labels are downloaded into ``foundation/model-training/datasets/cache``
(git-ignored). COCO images are CC BY 4.0 / Flickr terms; annotations CC BY 4.0.
"""

from __future__ import annotations

import argparse
import io
import random
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from edge_shared.coco import COCO_NAMES

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache" / "coco"
LABELS_URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0/coco2017labels.zip"
IMAGE_URL = "http://images.cocodataset.org/val2017/{stem}.jpg"
SEED = 2026
SPLITS = {"coco_eval500": 500, "coco_calib300": 300}


def fetch_labels() -> Path:
    labels_dir = CACHE / "labels" / "val2017"
    if labels_dir.exists() and any(labels_dir.iterdir()):
        return labels_dir
    print(f"downloading {LABELS_URL}")
    with urllib.request.urlopen(LABELS_URL) as resp:
        archive = zipfile.ZipFile(io.BytesIO(resp.read()))
    labels_dir.mkdir(parents=True, exist_ok=True)
    for name in archive.namelist():
        if "/labels/val2017/" in name and name.endswith(".txt"):
            (labels_dir / Path(name).name).write_bytes(archive.read(name))
    return labels_dir


def freeze_splits(labels_dir: Path) -> dict[str, list[str]]:
    """Reuse committed lists if present; otherwise sample once with a fixed seed."""
    paths = {name: HERE / f"{name}.txt" for name in SPLITS}
    if all(p.exists() for p in paths.values()):
        return {name: p.read_text().split() for name, p in paths.items()}
    stems = sorted(p.stem for p in labels_dir.glob("*.txt") if p.stat().st_size > 0)
    picked = random.Random(SEED).sample(stems, sum(SPLITS.values()))
    out, start = {}, 0
    for name, count in SPLITS.items():
        out[name] = sorted(picked[start : start + count])
        start += count
        paths[name].write_text("\n".join(out[name]) + "\n")
    return out


def fetch_image(stem: str) -> None:
    target = CACHE / "images" / "val2017" / f"{stem}.jpg"
    if target.exists() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(IMAGE_URL.format(stem=stem), timeout=60) as resp:
                target.write_bytes(resp.read())
            return
        except OSError:
            if attempt == 2:
                raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    labels_dir = fetch_labels()
    splits = freeze_splits(labels_dir)
    assert not set(splits["coco_eval500"]) & set(splits["coco_calib300"]), "splits must be disjoint"
    stems = sorted({s for group in splits.values() for s in group})
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(fetch_image, stems))
    for name, group in splits.items():
        listing = CACHE / f"{name}.txt"
        listing.write_text("\n".join(f"./images/val2017/{s}.jpg" for s in group) + "\n")
        config = {
            "path": str(CACHE),
            "train": f"{name}.txt",
            "val": f"{name}.txt",
            "names": dict(enumerate(COCO_NAMES)),
        }
        (CACHE / f"{name}.yaml").write_text(yaml.safe_dump(config, sort_keys=False))
        print(f"{name}: {len(group)} images -> {CACHE / (name + '.yaml')}")


if __name__ == "__main__":
    main()
