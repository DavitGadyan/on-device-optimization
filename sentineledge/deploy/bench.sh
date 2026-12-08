#!/usr/bin/env bash
# Record benchmarks ON the target device. Usage: sentineledge/deploy/bench.sh "Jetson Orin Nano 8GB"
# Writes device records (is_desktop_twin = false) to docs/benchmark-results/sentineledge/<slug>/; copy them back to the repo.
set -euo pipefail
DEVICE="$1"; SLUG=$(echo "$DEVICE" | tr 'A-Z ' 'a-z-')
cd "$(dirname "$0")/../.."; . .venv/bin/activate
OUT="docs/benchmark-results/sentineledge/$SLUG"
for a in artifacts/jetson/*.engine artifacts/yolo26n_*_ncnn_model; do
  [ -e "$a" ] || continue
  edge-bench "$a" --project sentineledge --warmup 50 --runs 500 --device-name "$DEVICE" --out "$OUT"
  edge-bench "$a" --project sentineledge --warmup 50 --duration 600 --device-name "$DEVICE" --out "$OUT" \
    --notes "Sustained 10 min run for thermal behaviour."
done
sudo systemctl stop sentineledge
python -m sentinel_agent.main bench --config ${SITE_CONFIG:-sentineledge/configs/demo.json} --seconds 300 --device --device-name "$DEVICE" --out "$OUT"
sudo systemctl start sentineledge
