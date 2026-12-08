# AeroScan companion computer and ground station (desktop twin). The Jetson build uses TensorRT instead of ONNX Runtime.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY foundation/shared /opt/shared
# mavsdk 4.x is a new native API; the companion uses the gRPC-based API, so stay below 4.
RUN --mount=type=cache,target=/root/.cache/pip pip install -e "/opt/shared[onnx]" "mavsdk>=2.8,<4" "fastapi>=0.115" "uvicorn[standard]>=0.32" pytest
WORKDIR /work
ENV PYTHONPATH=/work/foundation/shared:/work/aeroscan/companion REPO_ROOT=/work PYTHONUNBUFFERED=1
