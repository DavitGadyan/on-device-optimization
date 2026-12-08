# LocalPilot: llama.cpp (CPU build, AVX2), local embeddings and speech, FastAPI. No GPU on the dev machine.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake git libgomp1 && rm -rf /var/lib/apt/lists/*
COPY foundation/shared /opt/shared
RUN --mount=type=cache,target=/root/.cache/pip pip install -e "/opt/shared[onnx]"
# llama-cpp-python: prebuilt CPU wheel from the project's own index (a source build takes over 20 min on this machine).
# Pinned so the runtime version in the records is reproducible.
RUN --mount=type=cache,target=/root/.cache/pip pip install "llama-cpp-python==0.3.19" \
    --only-binary llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
# That wheel's libllama.so is linked against musl; Debian's musl package supplies the loader it names.
RUN apt-get update && apt-get install -y --no-install-recommends musl && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/lib/x86_64-linux-musl/libc.so /lib/libc.musl-x86_64.so.1
COPY localpilot/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install -r /tmp/requirements.txt
WORKDIR /work
ENV PYTHONPATH=/work/foundation/shared:/work/localpilot/api REPO_ROOT=/work PYTHONUNBUFFERED=1
