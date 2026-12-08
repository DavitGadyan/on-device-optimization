#!/usr/bin/env bash
# Desktop-twin benchmark set for SentinelEdge. Stops the live agent first so runs do not share the CPU.
# Writes records to docs/benchmark-results/sentineledge/twin/. Device runs use deploy/{jetson,pi}/bench.sh.
set -euo pipefail
trap '$DC --profile sentineledge start sentineledge-agent >/dev/null 2>&1 || true' EXIT  # never leave the agent stopped
cd "$(dirname "$0")/../.."
DC=foundation/scripts/dc
DEV="${TWIN_DEVICE_NAME:-$(grep -E '^TWIN_DEVICE_NAME=' .env | cut -d= -f2-)}"
$DC --profile sentineledge stop sentineledge-agent >/dev/null 2>&1 || true

# Accuracy and parity per input size (the spec's 320 / 416 / 640 comparison).
$DC --profile tools run --rm -T toolchain python foundation/model-training/export/validate_exports.py
$DC --profile tools run --rm -T toolchain python foundation/model-training/export/evaluate.py \
  artifacts/yolo26n_320_fp32.onnx artifacts/yolo26n_416_fp32.onnx

# Model-only latency, same machine, same threads as the agent uses per stream.
for s in 320 416 640; do
  $DC --profile tools run --rm -T toolchain edge-bench "artifacts/yolo26n_${s}_fp32.onnx" --project sentineledge \
    --warmup 20 --runs 200 --threads 2 --desktop-twin --device-name "$DEV" --out docs/benchmark-results/sentineledge/twin \
    --notes "ONNX Runtime CPU in Docker, 2 intra-op threads (the agent's per-stream setting)."
done

# End to end: both cameras at once, ingest to rules, 120 s.
docker run --rm -v "$PWD":/work -w /work -e TWIN_DEVICE_NAME="$DEV" --network none edge-portfolio/sentineledge:latest \
  python -m sentinel_agent.main bench --config sentineledge/configs/demo.json --data /tmp/sentinel-bench --seconds 120

