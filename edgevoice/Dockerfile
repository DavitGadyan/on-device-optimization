# EdgeVoice tools: Whisper export, evaluation, and the twin backend. CPU only (desktop twin).
FROM edge-portfolio/toolchain:latest
RUN --mount=type=cache,target=/root/.cache/pip pip install "transformers>=4.46,<5" "optimum[onnxruntime]>=1.23" \
    soundfile jiwer qai-hub "fastapi>=0.115" "uvicorn[standard]>=0.32" websockets
ENV PYTHONPATH=/work/foundation/shared:/work/edgevoice/core
