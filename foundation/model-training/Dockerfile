# Export + evaluation toolchain. linux/amd64 so it runs natively on an Intel
# Mac, where current PyTorch / TensorFlow wheels are no longer published.
FROM --platform=linux/amd64 python:3.12-slim

ENV PIP_RETRIES=10 PIP_DEFAULT_TIMEOUT=120 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    YOLO_CONFIG_DIR=/tmp/ultralytics MPLCONFIGDIR=/tmp/mpl

RUN apt-get update && apt-get install -y --no-install-recommends \
      libgl1 libglib2.0-0 libgomp1 curl unzip git cmake build-essential \
    && rm -rf /var/lib/apt/lists/*

# Large wheels sometimes drop mid-download through Docker Desktop's network
# proxy. `pipi` retries the whole install; the BuildKit cache mount keeps every
# wheel that did finish, so a retry only fetches what is missing.
RUN printf '#!/bin/sh\nfor attempt in 1 2 3 4 5 6; do pip install "$@" && exit 0; echo "pip failed (attempt $attempt), retrying"; sleep 5; done; exit 1\n' > /usr/local/bin/pipi \
    && chmod +x /usr/local/bin/pipi

# CPU-only torch keeps the image several GB smaller than the default CUDA wheels.
# Pinned below 2.15 because litert-torch 0.10 requires it; installing it first
# from the CPU index stops pip from replacing it with a CUDA build later.
RUN --mount=type=cache,target=/root/.cache/pip pipi --index-url https://download.pytorch.org/whl/cpu "torch==2.14.*" torchvision

# Installed in stages so a dropped download does not redo the whole set.
COPY foundation/model-training/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pipi "ultralytics>=8.4" "onnx>=1.16" "onnxruntime>=1.20" "onnxslim>=0.1.59"
RUN --mount=type=cache,target=/root/.cache/pip pipi --extra-index-url https://download.pytorch.org/whl/cpu -r /tmp/requirements.txt \
    && python -c "import torch; assert '+cpu' in torch.__version__, torch.__version__; print('torch', torch.__version__)"

COPY foundation/shared /opt/shared
RUN --mount=type=cache,target=/root/.cache/pip pipi -e "/opt/shared[onnx,dev]"

WORKDIR /work
# The repo is bind-mounted at /work; prefer its live copy of the shared package.
ENV PYTHONPATH=/work/foundation/shared
