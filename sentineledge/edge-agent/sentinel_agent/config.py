"""Site configuration: cameras, zones, tripwires and rule thresholds. Edited from the dashboard, reloaded live."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Point = tuple[float, float]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Zone(_M):
    id: str = Field(pattern=r"^[a-z0-9-]{1,32}$")
    name: str
    polygon: list[Point] = Field(min_length=3)
    kind: Literal["restricted", "occupancy"] = "restricted"
    classes: list[str] = ["person"]
    dwell_s: float | None = Field(default=None, gt=0)
    max_occupancy: int | None = Field(default=None, ge=0)

    @field_validator("polygon")
    @classmethod
    def _normalised(cls, v: list[Point]) -> list[Point]:
        if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in v):
            raise ValueError("polygon points are normalised to the frame: 0..1")
        return v


class Tripwire(_M):
    id: str = Field(pattern=r"^[a-z0-9-]{1,32}$")
    name: str
    a: Point
    b: Point
    classes: list[str] = ["person"]
    # Which crossing direction raises an event: "left_to_right" of a->b, the reverse, or both.
    direction: Literal["both", "left_to_right", "right_to_left"] = "both"


class Camera(_M):
    id: str = Field(pattern=r"^[a-z0-9-]{1,32}$")
    name: str
    source: str  # file path, rtsp:// URL, or a USB index like "usb:0"
    loop: bool = False  # loop file sources (demo replay)
    max_fps: float = Field(default=5.0, gt=0)
    zones: list[Zone] = []
    tripwires: list[Tripwire] = []


class Rules(_M):
    confidence: float = Field(default=0.35, ge=0.05, le=0.95)
    cooldown_s: float = Field(default=20.0, ge=0)
    retention_days: float = Field(default=7.0, gt=0)
    ppe_classes: list[str] = ["helmet", "vest"]


class SiteConfig(_M):
    site: str = "Demo warehouse"
    model: str = "artifacts/yolo26n_640_fp32.onnx"
    threads: int | None = 2
    track_classes: list[str] = ["person", "bicycle", "car", "motorcycle", "truck"]
    rules: Rules = Rules()
    cameras: list[Camera]


def load(path: str | Path) -> SiteConfig:
    return SiteConfig.model_validate_json(Path(path).read_text())


def save(cfg: SiteConfig, path: str | Path) -> None:
    p = Path(path)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg.model_dump(mode="json"), indent=2) + "\n")
    tmp.replace(p)  # atomic: the agent never reads a half-written file
