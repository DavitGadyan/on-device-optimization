# Desktop twin backend: the shared LiteRT adapter behind a small API.
FROM --platform=linux/amd64 python:3.12-slim
ENV PIP_NO_CACHE_DIR=1 PIP_RETRIES=10 PIP_DEFAULT_TIMEOUT=120 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY foundation/shared /opt/shared
RUN pip install -e "/opt/shared[litert]"
COPY pocketvision/twin/server/requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt
WORKDIR /work
ENV PYTHONPATH=/work/foundation/shared:/work/pocketvision/twin/server \
    ARTIFACTS_DIR=/work/artifacts RESULTS_DIR=/work/docs/benchmark-results
EXPOSE 8101
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8101"]
