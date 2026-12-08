# SentinelEdge edge agent + local API (one image, two commands). CPU build for the desktop twin;
# the Jetson and Pi use deploy/ instead.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY foundation/shared /opt/shared
RUN --mount=type=cache,target=/root/.cache/pip pip install -e "/opt/shared[onnx]"
COPY sentineledge/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install -r /tmp/requirements.txt
WORKDIR /work
ENV PYTHONPATH=/work/foundation/shared:/work/sentineledge/edge-agent:/work/sentineledge/api \
    REPO_ROOT=/work PYTHONUNBUFFERED=1
