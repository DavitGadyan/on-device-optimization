"""Check every product's demo folder: a 60 s (+-1) MP4, at least 4 PNG screenshots, and UPWORK.md within limits.

    python3 foundation/scripts/check_deliverables.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRODUCTS = ["pocketvision", "sentineledge", "edgevoice", "localpilot", "roboinspect", "aeroscan"]


def duration(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


def main() -> int:
    bad = 0
    for name in PRODUCTS:
        d = ROOT / name / "demo"
        problems = []
        videos = sorted(d.glob("*.mp4"))
        if not videos:
            problems.append("no MP4")
        for v in videos:
            s = duration(v)
            if abs(s - 60) > 1:
                problems.append(f"{v.name} is {s:.1f} s")
        pngs = sorted(d.glob("0[1-4]-*.png"))
        if len({p.name[:2] for p in pngs}) < 4:
            problems.append(f"{len(pngs)} numbered screenshots")
        up = d / "UPWORK.md"
        if not up.exists():
            problems.append("no UPWORK.md")
        else:
            t = up.read_text()
            title = re.search(r"## Title[^\n]*\n\n(.+)\n", t)
            desc = re.search(r"## Project description[^\n]*\n\n(.+?)\n\n", t, re.S)
            tags = re.search(r"## Skills / tags\n\n(.+)\n", t)
            if not title or len(title.group(1)) > 70:
                problems.append(f"title {len(title.group(1)) if title else 'missing'} chars")
            if not desc or len(desc.group(1)) > 600:
                problems.append(f"description {len(desc.group(1)) if desc else 'missing'} chars")
            if not tags:
                problems.append("no tags")
        status = "ok" if not problems else "; ".join(problems)
        bad += bool(problems)
        print(f"{name:13} {len(videos)} mp4, {len(pngs)} png  {status}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
