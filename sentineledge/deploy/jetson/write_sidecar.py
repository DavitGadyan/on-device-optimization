"""Write the artifact sidecar for a TensorRT engine built on this Jetson, copying the model facts from the ONNX source."""

import sys
from pathlib import Path

from edge_shared import artifact as artifact_io

engine, onnx, precision = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
meta = artifact_io.load_meta(onnx)
meta.format = "engine"
meta.precision = precision
meta.sha256 = artifact_io.sha256_path(engine)
meta.size_bytes = artifact_io.size_bytes(engine)
meta.exporter = {**meta.exporter, "built_on": "jetson (trtexec / TensorRT builder)"}
artifact_io.write_meta(engine, meta)
print("sidecar", artifact_io.meta_path(engine))
