"""Record the running simulated cell's measured statistics to docs/benchmark-results/roboinspect/evaluation_twin.json.

    python3 roboinspect/eval/record_cell.py --minutes 10      # cell must be running: foundation/scripts/dc --profile roboinspect up -d

Waits the given time so the statistics cover many spawned parts, then reads /api/stats from the bridge. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/benchmark-results/roboinspect/evaluation_twin.json"


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.load(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--api", default="http://127.0.0.1:8105")
    ap.add_argument("--device", default="MacBook Pro 13-inch 2020 (Intel Core i5-1038NG7), Docker, Gazebo software rendering")
    a = ap.parse_args()
    start = get(f"{a.api}/api/stats")
    time.sleep(a.minutes * 60)
    s = get(f"{a.api}/api/stats")
    acc = ROOT / "docs/benchmark-results/roboinspect/accuracy_parts_obb.json"
    out = {
        "is_desktop_twin": True, "simulation": True, "device": a.device, "host_os": f"{platform.system()} {platform.release()}",
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "window_minutes": a.minutes,
        **s,
        "frames_at_start": start.get("frames"),
        "detector": json.loads(acc.read_text()) if acc.exists() else None,
        "notes": ["Position error: pick point from the camera (pixel to belt plane) against the part's true pose from Gazebo.",
                  "Received to pose: wall-clock time from the image reaching the perception node to the published PoseStamped. Image age: simulation-clock time from the Gazebo image stamp to processing; Gazebo runs slower than real time here.",
                  "Statistics cover the last 300 processed frames (rolling window in the bridge); the pick and no-action shares use the same window."],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("receive_to_message_ms_median", "sim_age_ms_median", "position_error_mm_median", "yaw_error_deg_median", "samples", "pick_rate", "no_action_rate")}))


if __name__ == "__main__":
    main()
