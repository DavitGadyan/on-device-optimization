"""Device health readers. Anything that cannot be read returns ``None``.

Covers generic Linux/macOS (psutil), Raspberry Pi (vcgencmd, thermal zone)
and Jetson (thermal zones, GPU load sysfs). Nothing here estimates a value.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from pathlib import Path

import psutil

from .schemas import DeviceMetrics

_PROC = psutil.Process(os.getpid())
psutil.cpu_percent(interval=None)  # prime the counter so later reads are meaningful


def _read_float(path: str, scale: float = 1.0) -> float | None:
    try:
        return float(Path(path).read_text().strip()) * scale
    except (OSError, ValueError):
        return None


def read_temperature_c() -> float | None:
    """Hottest CPU/SoC thermal zone, in Celsius."""
    readings = []
    for zone in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        value = _read_float(zone, 1e-3)
        if value is not None and 0 < value < 150:
            readings.append(value)
    if readings:
        return max(readings)
    try:
        temps = psutil.sensors_temperatures()  # not available on macOS
    except (AttributeError, OSError):
        return None
    values = [t.current for group in temps.values() for t in group if t.current]
    return max(values) if values else None


def read_throttled() -> bool | None:
    """Raspberry Pi firmware throttling flags (currently throttled or capped)."""
    if not shutil.which("vcgencmd"):
        return None
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2).stdout
        flags = int(out.strip().split("=")[1], 16)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None
    return bool(flags & 0b1110)  # bits 1-3: freq capped, throttled, soft temp limit


def read_jetson_gpu_percent() -> float | None:
    for path in ("/sys/devices/platform/gpu.0/load", "/sys/devices/gpu.0/load", "/sys/devices/platform/bus@0/17000000.gpu/load"):
        value = _read_float(path, 0.1)
        if value is not None:
            return value
    return None


def device_description() -> dict[str, str | float | None]:
    """Best-effort hardware identity for benchmark records."""
    import platform

    model = None
    for path in ("/proc/device-tree/model", "/sys/firmware/devicetree/base/model"):
        try:
            model = Path(path).read_text().strip("\x00\n ")
            break
        except OSError:
            continue
    soc = platform.processor() or platform.machine()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith(("model name", "hardware")):
                soc = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    os_name, os_version = platform.system(), platform.release()
    try:
        release = dict(
            line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line
        )
        os_name = release.get("NAME", os_name).strip('"')
        os_version = f"{release.get('VERSION', '').strip(chr(34))} (kernel {platform.release()})".strip()
    except OSError:
        pass
    return {
        "device": model or platform.node(),
        "soc": soc,
        "ram_gb": round(psutil.virtual_memory().total / 2**30, 1),
        "os": os_name,
        "os_version": os_version,
    }


def read_device_metrics() -> DeviceMetrics:
    vm = psutil.virtual_memory()
    return DeviceMetrics(
        cpu_percent=psutil.cpu_percent(interval=None),
        ram_used_mb=(vm.total - vm.available) / 2**20,
        ram_total_mb=vm.total / 2**20,
        process_rss_mb=_PROC.memory_info().rss / 2**20,
        gpu_percent=read_jetson_gpu_percent(),
        temperature_c=read_temperature_c(),
        throttled=read_throttled(),
    )
