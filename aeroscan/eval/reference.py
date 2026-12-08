"""Reference object positions for the survey site, from the flight's own camera model with exact poses.

The simulator renders camera frames over a grid of known poses (20 m altitude, 12 headings 30 degrees apart), the same detector runs
on them, and each detection is geotagged with the exact pose. Detections of one object are merged. A flight is then
scored against this reference, so its geotag error comes only from telemetry timing and interpolation, not from the
detector or the renderer. Writes aeroscan/sim/site/reference_objects.json.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "aeroscan/companion"))
from aeroscan.camsim import Site, render  # noqa: E402
from aeroscan.geo import Pose, pixel_to_ground  # noqa: E402
from aeroscan.main import CAM, CLASSES, SITE_WIDTH_M  # noqa: E402
from edge_shared.adapter import create_adapter  # noqa: E402


def main(alt_m: float = 20.0, step_m: float = 6.0, conf: float = 0.35) -> None:
    site = Site.load(ROOT / "aeroscan/sim/site/pexels-9083321.jpg", SITE_WIDTH_M)
    model = ROOT / "artifacts/yolo26n_640_fp32.onnx"
    det = create_adapter(model)
    det.load_model(model, {"threads": 4})
    north, east = site.size_m
    obs: list[dict] = []  # every geotagged detection
    poses = 0
    for n in np.arange(-north / 2 + step_m / 2, north / 2, step_m):
        for e in np.arange(-east / 2 + step_m / 2, east / 2, step_m):
            for heading in range(0, 360, 30):  # labels depend on heading: cars read as "car" mainly at diagonal headings
                h = math.radians(heading)
                pose = Pose(0.0, float(n), float(e), -alt_m, (math.cos(h / 2), 0.0, 0.0, math.sin(h / 2)))
                frame = render(site, CAM, pose)
                if frame is None:
                    continue
                poses += 1
                for d in det.detect(frame, conf).detections:
                    if d.class_name not in CLASSES:
                        continue
                    g = pixel_to_ground((d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, CAM, pose)
                    if g is not None:
                        obs.append({"class": d.class_name, "n": g[0], "e": g[1], "conf": d.confidence})
    # Merge observations of the same object (same class within 2 m), averaging their positions.
    found: list[dict] = []
    for o in sorted(obs, key=lambda x: -x["conf"]):
        near = [f for f in found if f["class"] == o["class"] and math.hypot(f["n"] - o["n"], f["e"] - o["e"]) <= 2.0]
        if near:
            f = near[0]
            f["_n"].append(o["n"]); f["_e"].append(o["e"])
            f["n"], f["e"] = float(np.mean(f["_n"])), float(np.mean(f["_e"]))
        else:
            found.append({"class": o["class"], "n": o["n"], "e": o["e"], "conf": o["conf"], "_n": [o["n"]], "_e": [o["e"]]})
    objects = [{"class": f["class"], "n": round(f["n"], 3), "e": round(f["e"], 3), "conf": round(f["conf"], 3), "views": len(f["_n"])}
               for f in found if len(f["_n"]) >= 2]  # seen from at least two poses: drops one-off false positives
    out = ROOT / "aeroscan/sim/site/reference_objects.json"
    out.write_text(json.dumps({"method": f"flight camera model ({CAM.width}x{CAM.height}, {math.degrees(CAM.hfov_rad):.0f} deg) rendered at "
                                         f"{poses} exact poses ({alt_m:.0f} m, {step_m:.0f} m grid, 12 headings), same detector at "
                                         f"conf {conf}, merged within 2 m, kept if seen from 2+ poses", "objects": objects}, indent=1))
    print(len(objects), "reference objects from", poses, "poses;", {c: sum(o["class"] == c for o in objects) for c in sorted(CLASSES)})


if __name__ == "__main__":
    main()
