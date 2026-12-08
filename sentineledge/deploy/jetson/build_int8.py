"""TensorRT INT8 engine with entropy calibration on the frozen coco_calib300 list (same images as the LiteRT INT8 model)."""

import argparse
from pathlib import Path

import cv2
import numpy as np
import pycuda.autoinit  # noqa: F401
import pycuda.driver as cuda
import tensorrt as trt
from edge_shared.preprocessing import preprocess_bgr

ap = argparse.ArgumentParser()
ap.add_argument("--onnx", required=True)
ap.add_argument("--calib", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--images", default="foundation/model-training/datasets/cache/coco/images")
a = ap.parse_args()

size = int(Path(a.onnx).stem.split("_")[1])
files = [Path(a.images) / line.strip() for line in Path(a.calib).read_text().split() if line.strip()]


class Calibrator(trt.IInt8EntropyCalibrator2):
    def __init__(self):
        super().__init__()
        self.i = 0
        self.buf = cuda.mem_alloc(3 * size * size * 4)
        self.cache = Path(a.out).with_suffix(".calib")

    def get_batch_size(self):
        return 1

    def get_batch(self, names):
        while self.i < len(files):
            img = cv2.imread(str(files[self.i]))
            self.i += 1
            if img is None:
                continue
            x, _ = preprocess_bgr(img, size, size, "NCHW", "float32")
            cuda.memcpy_htod(self.buf, np.ascontiguousarray(x))
            return [int(self.buf)]
        return None

    def read_calibration_cache(self):
        return self.cache.read_bytes() if self.cache.exists() else None

    def write_calibration_cache(self, cache):
        self.cache.write_bytes(cache)


logger = trt.Logger(trt.Logger.INFO)
builder = trt.Builder(logger)
network = builder.create_network(1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH))
parser = trt.OnnxParser(network, logger)
if not parser.parse(Path(a.onnx).read_bytes()):
    raise SystemExit("\n".join(str(parser.get_error(i)) for i in range(parser.num_errors)))
config = builder.create_builder_config()
config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, 2 << 30)
config.set_flag(trt.BuilderFlag.INT8)
config.set_flag(trt.BuilderFlag.FP16)  # layers that do not quantise fall back to FP16, not FP32
config.int8_calibrator = Calibrator()
engine = builder.build_serialized_network(network, config)
Path(a.out).write_bytes(engine)
print("wrote", a.out)
