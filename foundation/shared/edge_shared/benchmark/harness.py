"""Benchmark harness producing spec section 13 records.

Rules it enforces:
* every number comes from a measured loop on the machine running this code;
* warm-up iterations are excluded and their count recorded;
* values that cannot be read on the device are stored as ``None``.
"""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np

from ..adapter import InferenceAdapter
from ..device_metrics import device_description, read_device_metrics
from ..schemas import BenchmarkRecord, LatencyStats


def latency_stats(samples_ms: Sequence[float]) -> LatencyStats:
    a = np.asarray(samples_ms, dtype=np.float64)
    if a.size == 0:
        raise ValueError("no samples")
    return LatencyStats(
        median_ms=float(np.percentile(a, 50)),
        p90_ms=float(np.percentile(a, 90)),
        p95_ms=float(np.percentile(a, 95)),
        mean_ms=float(a.mean()),
        min_ms=float(a.min()),
        max_ms=float(a.max()),
    )


class _PeakSampler:
    """Samples RSS, temperature and throttling in the background during a run."""

    def __init__(self, interval_s: float = 0.5) -> None:
        self.interval_s = interval_s
        self.peak_rss_mb: float | None = None
        self.throttled: bool | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _sample(self) -> None:
        m = read_device_metrics()
        if m.process_rss_mb is not None:
            self.peak_rss_mb = max(self.peak_rss_mb or 0.0, m.process_rss_mb)
        if m.throttled is not None:
            self.throttled = bool(self.throttled) or m.throttled

    def _run(self) -> None:
        while not self._stop.wait(self.interval_s):
            self._sample()

    def __enter__(self) -> _PeakSampler:
        self._sample()
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(timeout=2)
        self._sample()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def run_model_benchmark(
    adapter: InferenceAdapter,
    project: str,
    warmup: int = 20,
    runs: int = 200,
    duration_s: float | None = None,
    is_desktop_twin: bool = False,
    device_override: dict | None = None,
    make_input: Callable[[], np.ndarray] | None = None,
    notes: str | None = None,
    ambient_notes: str | None = None,
) -> BenchmarkRecord:
    """Model-only latency. With ``duration_s`` set it becomes a sustained run."""
    meta = adapter._require_meta()
    info = adapter.get_runtime_info()
    hw = {**device_description(), **(device_override or {})}
    x = (make_input or adapter.dummy_input)()

    adapter.warmup(warmup)
    temp_start = read_device_metrics().temperature_c
    samples: list[float] = []
    started = time.perf_counter()
    with _PeakSampler() as sampler:
        while True:
            t0 = time.perf_counter()
            adapter.infer(x)
            samples.append((time.perf_counter() - t0) * 1e3)
            if duration_s is not None:
                if time.perf_counter() - started >= duration_s:
                    break
            elif len(samples) >= runs:
                break
    elapsed = time.perf_counter() - started
    temp_end = read_device_metrics().temperature_c
    stats = latency_stats(samples)

    kind = "sustained" if duration_s is not None else "model_only"
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    record_id = "_".join(
        [_slug(project), _slug(str(hw["device"]))[:32], _slug(info.runtime), _slug(meta.model_name), meta.precision,
         f"{meta.input_shape[-1]}", kind, stamp]
    )
    return BenchmarkRecord(
        record_id=record_id,
        project=project,
        kind=kind,
        is_desktop_twin=is_desktop_twin,
        device=str(hw["device"]),
        soc=hw.get("soc"),
        ram_gb=hw.get("ram_gb"),
        os=str(hw["os"]),
        os_version=str(hw["os_version"]),
        runtime=info.runtime,
        runtime_version=info.runtime_version,
        provider=info.provider,
        threads=info.threads,
        model_name=meta.model_name,
        model_version=meta.model_version,
        artifact_sha256=meta.sha256,
        artifact_size_bytes=meta.size_bytes,
        precision=meta.precision,
        input_desc=f"{'x'.join(map(str, meta.input_shape))} {meta.layout} {meta.input_dtype}, batch 1",
        warmup_iterations=warmup,
        measured_iterations=len(samples),
        duration_s=round(elapsed, 3),
        latency=stats,
        throughput=round(len(samples) / elapsed, 3),
        throughput_unit="fps",
        peak_rss_mb=sampler.peak_rss_mb,
        temperature_start_c=temp_start,
        temperature_end_c=temp_end,
        throttling_observed=sampler.throttled,
        ambient_notes=ambient_notes,
        notes=notes,
    )


def save_record(record: BenchmarkRecord, out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{record.record_id}.json"
    path.write_text(record.model_dump_json(indent=2) + "\n")
    return path


def load_records(results_dir: str | Path) -> list[BenchmarkRecord]:
    """Every benchmark record under a results directory, newest first.

    The directory also holds accuracy and parity reports; only files shaped
    like a benchmark record are read, and a malformed record raises.
    """
    import json

    records = []
    for path in sorted(Path(results_dir).rglob("*.json")):
        data = json.loads(path.read_text())
        if not (isinstance(data, dict) and "record_id" in data and "latency" in data):
            continue
        records.append(BenchmarkRecord.model_validate(data))
    return sorted(records, key=lambda r: r.recorded_at, reverse=True)
