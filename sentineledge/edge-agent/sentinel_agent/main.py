"""Entry point.

    python -m sentinel_agent.main run   --config sentineledge/configs/demo.json --data sentineledge/data
    python -m sentinel_agent.main bench --config ... --seconds 120   # end-to-end record, all cameras
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import time
from pathlib import Path

from edge_shared.benchmark.harness import latency_stats, save_record
from edge_shared.device_metrics import device_description
from edge_shared.schemas import BenchmarkRecord

from . import config as cfgmod
from .pipeline import CameraPipeline
from .store import EventStore

log = logging.getLogger("sentinel")
REPO = Path(os.environ.get("REPO_ROOT", ".")).resolve()


def start(cfg_path: Path, data: Path) -> tuple[list[CameraPipeline], EventStore]:
    cfg = cfgmod.load(cfg_path)
    store = EventStore(data)
    live = data / "live"
    live.mkdir(parents=True, exist_ok=True)
    pipes = [CameraPipeline(cam, cfg, store, live, REPO) for cam in cfg.cameras]
    for p in pipes:
        p.start()
    log.info("running %d camera(s) with %s", len(pipes), cfg.model)
    return pipes, store


def run(cfg_path: Path, data: Path) -> None:
    pipes, store = start(cfg_path, data)
    stop = {"now": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(now=True))
    mtime = cfg_path.stat().st_mtime
    last_purge = 0.0
    try:
        while not stop["now"]:
            time.sleep(1)
            m = cfg_path.stat().st_mtime
            if m != mtime:  # zones edited in the dashboard: apply without a restart
                mtime = m
                try:
                    cfg = cfgmod.load(cfg_path)
                    for p in pipes:
                        p.reconfigure(cfg)
                    log.info("configuration reloaded")
                except Exception as exc:  # a bad edit must not stop detection
                    log.error("configuration rejected, keeping the previous one: %s", exc)
            if time.time() - last_purge > 3600:
                last_purge = time.time()
                n = store.purge(pipes[0].cfg.rules.retention_days)
                if n:
                    log.info("retention: removed %d old events", n)
    except KeyboardInterrupt:
        pass
    for p in pipes:
        p.stop_flag.set()


def bench(cfg_path: Path, data: Path, seconds: float, out: Path, device: str | None, twin: bool) -> None:
    """End-to-end: frame taken from the source to rules evaluated, for every camera running at once."""
    pipes, _ = start(cfg_path, data)
    time.sleep(seconds)
    for p in pipes:
        p.stop_flag.set()
    time.sleep(1)
    hw = {**device_description(), **({"device": device} if device else {})}
    for p in pipes:
        frames = list(p.timings["frame"])
        if len(frames) < 10:
            log.error("camera %s: only %d frames, no record written", p.camera.id, len(frames))
            continue
        meta, info = p.adapter.meta, p.adapter.get_runtime_info()
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        rec = BenchmarkRecord(
            record_id=f"sentineledge_{p.camera.id}_{info.runtime}_{meta.model_name}_{meta.precision}_{meta.input_shape[-1]}_end_to_end_{stamp}",
            project="sentineledge", kind="end_to_end", is_desktop_twin=twin, device=str(hw["device"]), soc=hw.get("soc"),
            ram_gb=hw.get("ram_gb"), os=str(hw["os"]), os_version=str(hw["os_version"]), runtime=info.runtime,
            runtime_version=info.runtime_version, provider=info.provider, threads=info.threads, model_name=meta.model_name,
            model_version=meta.model_version, artifact_sha256=meta.sha256, artifact_size_bytes=meta.size_bytes,
            precision=meta.precision,
            input_desc=f"{meta.input_shape[-1]}px; {len(pipes)} stream(s) at once; camera {p.camera.id}",
            warmup_iterations=5, measured_iterations=len(frames), duration_s=seconds, latency=latency_stats(frames),
            throughput=round(len(frames) / seconds, 3), throughput_unit="fps",
            notes=f"Pipeline per frame: ingest, detect, track, rules, event. Frame cap {p.camera.max_fps} fps per stream.",
        )
        print(save_record(rec, out))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["run", "bench"])
    ap.add_argument("--config", type=Path, default=Path("sentineledge/configs/demo.json"))
    ap.add_argument("--data", type=Path, default=Path("sentineledge/data"))
    ap.add_argument("--seconds", type=float, default=120)
    ap.add_argument("--out", type=Path, default=Path("docs/benchmark-results/sentineledge/twin"))
    ap.add_argument("--device-name", default=os.environ.get("TWIN_DEVICE_NAME"))
    ap.add_argument("--device", action="store_true", help="record as a target device, not as the desktop twin")
    a = ap.parse_args()
    if a.command == "run":
        run(a.config, a.data)
    else:
        bench(a.config, a.data, a.seconds, a.out, a.device_name, twin=not a.device)


if __name__ == "__main__":
    main()
