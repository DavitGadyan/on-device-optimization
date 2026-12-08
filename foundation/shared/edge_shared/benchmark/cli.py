"""``edge-bench``: run a model benchmark on this machine and store the record.

    edge-bench artifacts/yolo26n_fp32.onnx --project pocketvision --runs 200
    edge-bench artifacts/yolo26n_ncnn_model --project sentineledge --duration 600 --threads 4
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..adapter import create_adapter
from .harness import run_model_benchmark, save_record


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("artifact", type=Path)
    p.add_argument("--project", required=True)
    p.add_argument("--warmup", type=int, default=20)
    p.add_argument("--runs", type=int, default=200)
    p.add_argument("--duration", type=float, default=None, help="sustained run length in seconds")
    p.add_argument("--threads", type=int, default=None)
    p.add_argument("--providers", nargs="*", default=None, help="ONNX Runtime execution providers, in order")
    p.add_argument("--device-name", default=None, help="override the detected device name, e.g. 'Jetson Orin Nano 8GB'")
    p.add_argument("--desktop-twin", action="store_true", help="mark as a development-machine run, not a target device")
    p.add_argument("--notes", default=None)
    p.add_argument("--ambient", default=None, help="ambient temperature / cooling / power mode notes")
    p.add_argument("--out", type=Path, default=Path("docs/benchmark-results"))
    args = p.parse_args(argv)

    adapter = create_adapter(args.artifact)
    config: dict = {}
    if args.threads:
        config["threads"] = args.threads
    if args.providers:
        config["providers"] = args.providers
    if args.device_name:
        config["device_name"] = args.device_name
    adapter.load_model(args.artifact, config)
    try:
        record = run_model_benchmark(
            adapter,
            project=args.project,
            warmup=args.warmup,
            runs=args.runs,
            duration_s=args.duration,
            is_desktop_twin=args.desktop_twin,
            device_override={"device": args.device_name} if args.device_name else None,
            notes=args.notes,
            ambient_notes=args.ambient,
        )
    finally:
        adapter.close()
    out = args.out if args.project in args.out.parts else args.out / args.project  # no doubled project folder
    path = save_record(record, out)
    summary = {
        "saved": str(path),
        "device": record.device,
        "runtime": f"{record.runtime} {record.runtime_version} ({record.provider})",
        "median_ms": round(record.latency.median_ms, 2),
        "p95_ms": round(record.latency.p95_ms, 2),
        "fps": record.throughput,
        "iterations": record.measured_iterations,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
