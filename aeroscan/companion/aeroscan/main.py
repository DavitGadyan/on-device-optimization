"""AeroScan companion: fly a survey through PX4 (MAVSDK), run advisory perception, geotag, store, sync.

    python -m aeroscan.main fly --px4 udp://:14540 --delay 0.0

Safety: perception output never commands the vehicle. The flight stack flies the uploaded mission and owns every
failsafe; the companion only uploads the plan, starts it, and asks for RTL when the plan is done. Inference can be
switched off from the ground station at any time (data/control.json) without touching the flight.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import psutil
from edge_shared.adapter import create_adapter

from .camsim import Site, render
from .geo import Camera, Pose, TelemetryBuffer, lawnmower, pixel_to_ground
from .store import EventStore

ROOT = Path(os.environ.get("REPO_ROOT", ".")).resolve()
DATA = ROOT / "aeroscan/data"
CLASSES = {"car", "truck", "bus", "motorcycle", "bicycle", "person"}
CAM = Camera(960, 540, math.radians(70))
SITE_WIDTH_M = 66.0  # measured from vehicle length in the photo: about 270 px for a 4.5 m car


def ned_to_latlon(home_lat: float, home_lon: float, n: float, e: float) -> tuple[float, float]:
    r = 6378137.0
    return home_lat + math.degrees(n / r), home_lon + math.degrees(e / (r * math.cos(math.radians(home_lat))))


def euler(q) -> tuple[float, float, float]:
    w, x, y, z = q
    roll = math.degrees(math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, 2 * (w * y - z * x)))))
    yaw = math.degrees(math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    return roll, pitch, yaw


class Inventory:
    """One record per physical object: a detection within `radius_m` of a known object of the same class is a re-sighting."""

    def __init__(self, radius_m: float = 2.5) -> None:
        self.radius = radius_m
        self.objects: list[dict] = []

    def observe(self, cls: str, n: float, e: float, conf: float) -> tuple[dict, bool]:
        for o in self.objects:
            if o["class"] == cls and math.hypot(o["n"] - n, o["e"] - e) < self.radius:
                k = o["seen"]
                o["n"], o["e"] = (o["n"] * k + n) / (k + 1), (o["e"] * k + e) / (k + 1)  # running mean position
                o["seen"] += 1
                o["conf"] = max(o["conf"], conf)
                return o, False
        o = {"id": len(self.objects) + 1, "class": cls, "n": n, "e": e, "seen": 1, "conf": conf}
        self.objects.append(o)
        return o, True


class Companion:
    def __init__(self, px4: str, delay_s: float, alt: float, spacing: float, speed: float, ground_url: str) -> None:
        self.px4, self.delay, self.alt, self.spacing, self.speed, self.ground = px4, delay_s, alt, spacing, speed, ground_url
        self.mission = time.strftime("M%Y%m%d-%H%M%S")
        self.buf = TelemetryBuffer(keep_s=30)
        self.store = EventStore(DATA)
        self.site = Site.load(ROOT / "aeroscan/sim/site/pexels-9083321.jpg", SITE_WIDTH_M)
        model = ROOT / "artifacts/yolo26n_640_fp32.onnx"
        self.det = create_adapter(model)
        self.det.load_model(model, {"threads": 2})
        self.det.warmup(3)
        self.model_version = self.det.meta.model_version
        self.inventory = Inventory()
        self.home = (47.397742, 8.545594)  # replaced by the vehicle's reported home
        self.state = {"mode": "?", "battery": None, "in_air": False, "progress": [0, 0], "armed": False}
        self.frames = self.dropped = 0
        self.timing = {"render": [], "detect": [], "geotag": [], "store": [], "frame_to_event": []}
        (DATA / "live").mkdir(parents=True, exist_ok=True)
        self.done = False

    # ---------- control file written by the ground station (perception switch, simulated link) ----------
    def control(self) -> dict:
        try:
            return json.loads((DATA / "control.json").read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {"perception": True, "link": True}

    async def run(self) -> None:
        from mavsdk import System
        from mavsdk.mission import MissionItem, MissionPlan

        drone = System()
        await drone.connect(system_address=self.px4)
        async for s in drone.core.connection_state():
            if s.is_connected:
                break
        async for h in drone.telemetry.health():
            if h.is_global_position_ok and h.is_home_position_ok:
                break
        async for home in drone.telemetry.home():
            self.home = (home.latitude_deg, home.longitude_deg)
            break
        await drone.telemetry.set_rate_position_velocity_ned(20)
        await drone.telemetry.set_rate_attitude_quaternion(20)
        tasks = [asyncio.create_task(c) for c in (self.pos_loop(drone), self.att_loop(drone), self.misc_loop(drone),
                                                   self.camera_loop(), self.sync_loop(), self.health_loop())]
        north_m, east_m = self.site.size_m
        plan = lawnmower(east_m - 16, north_m - 16, self.spacing, self.alt, origin_ne=(-(north_m - 16) / 2, -(east_m - 16) / 2))
        items = []
        for n, e, up in plan:
            lat, lon = ned_to_latlon(*self.home, n, e)
            items.append(MissionItem(lat, lon, up, self.speed, True, float("nan"), float("nan"), MissionItem.CameraAction.NONE,
                                     float("nan"), float("nan"), 1.0, float("nan"), float("nan"), MissionItem.VehicleAction.NONE))
        (DATA / "live" / "plan.json").write_text(json.dumps({"mission": self.mission, "waypoints": plan, "alt_m": self.alt,
                                                              "spacing_m": self.spacing, "speed_m_s": self.speed, "home": self.home}))
        await drone.mission.set_return_to_launch_after_mission(True)
        await drone.mission.upload_mission(MissionPlan(items))
        # PX4 can refuse arming or the mission start for a few seconds after its estimator reports OK: retry.
        from mavsdk.action import ActionError
        from mavsdk.mission import MissionError
        for attempt in range(10):
            try:
                await drone.action.arm()
                await drone.mission.start_mission()
                break
            except (ActionError, MissionError) as e:
                if attempt == 9:
                    raise
                print(f"start refused ({e}); retry {attempt + 1}/9", flush=True)
                await asyncio.sleep(2)
        async for p in drone.mission.mission_progress():
            self.state["progress"] = [p.current, p.total]
            if p.current == p.total and p.total:
                break
        async for in_air in drone.telemetry.in_air():  # RTL and land are flown by PX4
            if not in_air:
                break
        self.done = True
        await asyncio.sleep(2)
        for t in tasks:
            t.cancel()
        self.store.commit()
        self.store.sync(self.send)
        self.write_summary()

    async def pos_loop(self, drone) -> None:
        self.att = (1.0, 0.0, 0.0, 0.0)
        async for pv in drone.telemetry.position_velocity_ned():
            p = pv.position
            self.buf.add(Pose(time.monotonic(), p.north_m, p.east_m, p.down_m, self.att))

    async def att_loop(self, drone) -> None:
        async for q in drone.telemetry.attitude_quaternion():
            self.att = (q.w, q.x, q.y, q.z)

    async def misc_loop(self, drone) -> None:
        async def mode():
            async for m in drone.telemetry.flight_mode():
                self.state["mode"] = str(m)
        async def batt():
            async for b in drone.telemetry.battery():
                self.state["battery"] = round(b.remaining_percent, 1)
        async def armed():
            async for a in drone.telemetry.armed():
                self.state["armed"] = a
        await asyncio.gather(mode(), batt(), armed())

    async def camera_loop(self) -> None:
        period = 0.2
        while not self.done:
            t0 = time.monotonic()
            frame_ts = t0
            render_pose = self.buf.at(frame_ts - self.delay) if self.buf.poses else None
            tag_pose = self.buf.at(frame_ts)
            if render_pose is None or tag_pose is None or -tag_pose.d < 5:  # nothing to see on the ground
                await asyncio.sleep(period)
                continue
            frame = await asyncio.to_thread(render, self.site, CAM, render_pose)
            t1 = time.monotonic()
            self.frames += 1
            dets, t2 = [], t1
            if frame is not None and self.control().get("perception", True):
                res = await asyncio.to_thread(self.det.detect, frame, 0.35)
                dets = [d for d in res.detections if d.class_name in CLASSES]
                t2 = time.monotonic()
                await asyncio.to_thread(self.handle, frame, dets, tag_pose, frame_ts, t1, t2)
            self.timing["render"].append((t1 - t0) * 1000)
            if dets or t2 > t1:
                self.timing["detect"].append((t2 - t1) * 1000)
            if frame is not None:
                small = cv2.resize(frame, (640, 360))
                ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 78])
                if ok:
                    self._write("frame.jpg", jpg.tobytes())
                self._write("live.json", json.dumps(self.live(tag_pose, dets)).encode())
            spare = period - (time.monotonic() - t0)
            if spare > 0:
                await asyncio.sleep(spare)
            else:
                self.dropped += 1

    def handle(self, frame, dets, pose: Pose, frame_ts: float, t_render: float, t_detect: float) -> None:
        t_geo0 = time.monotonic()
        roll, pitch, yaw = euler(pose.q)
        for d in dets:
            g = pixel_to_ground((d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, CAM, pose)
            if g is None:
                continue
            obj, new = self.inventory.observe(d.class_name, g[0], g[1], d.confidence)
            if not new:
                continue
            t_store0 = time.monotonic()
            lat, lon = ned_to_latlon(*self.home, g[0], g[1])
            pad = 8
            x1, y1, x2, y2 = (max(0, int(d.x1) - pad), max(0, int(d.y1) - pad), min(frame.shape[1], int(d.x2) + pad), min(frame.shape[0], int(d.y2) + pad))
            self.store.add({"mission": self.mission, "ts": time.time(), "frame_ts": frame_ts, "class_name": d.class_name,
                            "confidence": round(d.confidence, 3), "north": round(g[0], 3), "east": round(g[1], 3), "lat": lat, "lon": lon,
                            "alt_m": round(-pose.d, 2), "roll_deg": round(roll, 2), "pitch_deg": round(pitch, 2), "yaw_deg": round(yaw, 2),
                            "model_version": self.model_version, "latency_ms": round((time.monotonic() - frame_ts) * 1000, 1),
                            "details": {"object_id": obj["id"], "camera_delay_s": self.delay}},
                           frame[y1:y2, x1:x2].copy(), blur=d.class_name == "person")
            self.timing["store"].append((time.monotonic() - t_store0) * 1000)
            self.timing["frame_to_event"].append((time.monotonic() - frame_ts) * 1000)
        self.timing["geotag"].append((time.monotonic() - t_geo0) * 1000)

    def live(self, pose: Pose, dets) -> dict:
        roll, pitch, yaw = euler(pose.q)
        last = lambda k: round(self.timing[k][-1], 1) if self.timing[k] else None  # noqa: E731
        return {"mission": self.mission, "t": time.time(), "pose": {"n": round(pose.n, 2), "e": round(pose.e, 2), "alt": round(-pose.d, 2),
                "roll": round(roll, 1), "pitch": round(pitch, 1), "yaw": round(yaw, 1)}, "state": self.state,
                "detections": [{"x1": d.x1, "y1": d.y1, "x2": d.x2, "y2": d.y2, "class_name": d.class_name, "confidence": round(d.confidence, 3)} for d in dets],
                "frame_size": [CAM.width, CAM.height], "objects": len(self.inventory.objects), "frames": self.frames, "dropped": self.dropped,
                "stage_ms": {"render": last("render"), "detect": last("detect"), "geotag": last("geotag"), "store": last("store")},
                "perception": self.control().get("perception", True), "camera_delay_s": self.delay}

    def _write(self, name: str, data: bytes) -> None:
        tmp = DATA / "live" / f".{name}.tmp"
        tmp.write_bytes(data)
        tmp.replace(DATA / "live" / name)

    def send(self, batch: list[dict]) -> bool:
        if not self.control().get("link", True):
            return False
        try:
            req = urllib.request.Request(f"{self.ground}/api/ingest", data=json.dumps(batch).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3) as r:
                return r.status == 200
        except OSError:
            return False

    async def sync_loop(self) -> None:
        while not self.done:
            await asyncio.to_thread(self.store.sync, self.send)
            await asyncio.sleep(3)

    async def health_loop(self) -> None:
        proc = psutil.Process()
        while not self.done:
            pose = self.buf.poses[-1] if self.buf.poses else None
            if pose:
                self.store.telemetry((time.time(), pose.n, pose.e, -pose.d, euler(pose.q)[2], self.state["mode"], self.state["battery"], self.mission))
            temps = psutil.sensors_temperatures() if hasattr(psutil, "sensors_temperatures") else {}
            t = next((v[0].current for v in temps.values() if v), None)
            self._write("health.json", json.dumps({"t": time.time(), "cpu_percent": psutil.cpu_percent(), "rss_mb": round(proc.memory_info().rss / 2**20, 1),
                                                   "temperature_c": t, "frames": self.frames, "dropped": self.dropped,
                                                   "detect_ms_median": round(float(np.median(self.timing["detect"][-50:])), 1) if self.timing["detect"] else None,
                                                   "unsynced": self.store.db.execute("SELECT COUNT(*) FROM events WHERE synced=0").fetchone()[0]}).encode())
            self.store.commit()
            await asyncio.sleep(1)

    def write_summary(self) -> None:
        def stats(x):
            return {"median": round(float(np.median(x)), 1), "p95": round(float(np.percentile(x, 95)), 1), "n": len(x)} if x else None
        out = {"mission": self.mission, "camera_delay_s": self.delay, "alt_m": self.alt, "speed_m_s": self.speed, "frames": self.frames,
               "dropped": self.dropped, "objects": len(self.inventory.objects), "inventory": self.inventory.objects,
               "timing_ms": {k: stats(v) for k, v in self.timing.items()}, "model_version": self.model_version,
               "samples_ms": {k: [round(x, 2) for x in v[-5000:]] for k, v in self.timing.items()}}
        (DATA / "missions").mkdir(exist_ok=True)
        (DATA / "missions" / f"{self.mission}.json").write_text(json.dumps(out, indent=1))
        print(json.dumps({k: v for k, v in out.items() if k not in ("inventory", "samples_ms")}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["fly"])
    ap.add_argument("--px4", default=os.environ.get("PX4_URL", "udp://:14540"))
    ap.add_argument("--delay", type=float, default=0.0, help="camera lags telemetry by this many seconds (sync experiment)")
    ap.add_argument("--alt", type=float, default=20.0)
    ap.add_argument("--spacing", type=float, default=12.0)
    ap.add_argument("--speed", type=float, default=4.0)
    ap.add_argument("--ground", default=os.environ.get("GROUND_URL", "http://127.0.0.1:8106"))
    a = ap.parse_args()
    code = 0
    try:
        asyncio.run(Companion(a.px4, a.delay, a.alt, a.spacing, a.speed, a.ground).run())
    except Exception:
        import traceback
        traceback.print_exc()
        code = 1
    # MAVSDK's server process and gRPC threads keep the interpreter alive after the mission (or an error): exit.
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    main()
