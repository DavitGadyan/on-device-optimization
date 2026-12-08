#!/usr/bin/env bash
# Raspberry Pi 4 (Raspberry Pi OS 64-bit): NCNN on the CPU. No accelerator is assumed; the Pi 4 has no NPU.
# Use the 320 or 416 px model and a low frame cap; watch vcgencmd for throttling.
set -euo pipefail
REPO="${REPO:-$HOME/edge-portfolio}"
cd "$REPO"
echo "== versions"; cat /etc/os-release | head -3; uname -m; vcgencmd version | head -1 || true
sudo apt-get update && sudo apt-get install -y python3-venv python3-opencv
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
pip install -U pip
pip install -e "foundation/shared[ncnn,dev]" fastapi "uvicorn[standard]"
python3 -c "import ncnn; print('ncnn', ncnn.__version__)"
# NCNN models are exported on the dev machine (foundation/scripts/export_models.sh --formats ncnn --imgsz 320 416)
# and copied with their sidecars; NCNN params are portable across ARM64 CPUs, unlike TensorRT engines.
ls artifacts/*_ncnn_model
sudo cp sentineledge/deploy/jetson/sentineledge.service /etc/systemd/system/sentineledge.service
sudo systemctl daemon-reload && sudo systemctl enable --now sentineledge
echo "Done. Run sentineledge/deploy/bench.sh 'Raspberry Pi 4 Model B 4GB' to record benchmarks."
