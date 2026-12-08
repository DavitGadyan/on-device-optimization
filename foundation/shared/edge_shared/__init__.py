"""Shared contracts for every deployment in the portfolio.

One preprocessing path, one postprocessing path and one benchmark record
format, so numbers from different runtimes and devices are comparable.
"""

from .schemas import (  # noqa: F401
    ArtifactMeta,
    BenchmarkRecord,
    Detection,
    DeviceMetrics,
    InferenceResult,
    RuntimeInfo,
)

__version__ = "0.1.0"
