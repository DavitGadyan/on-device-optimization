#!/usr/bin/env bash
# Jetson Orin Nano: install the agent and build TensorRT engines ON THE DEVICE.
# Engines are tied to the GPU, JetPack, CUDA and TensorRT versions, so they are never copied from another machine.
# Tested matrix to record in docs/deployment-guides/sentineledge-jetson.md after the first run:
#   JetPack, L4T, CUDA, TensorRT, Python, OpenCV versions (this script prints them).
set -euo pipefail
REPO="${REPO:-$HOME/edge-portfolio}"
cd "$REPO"

echo "== versions"
cat /etc/nv_tegra_release || true
dpkg-query -W -f='${Package} ${Version}\n' nvidia-jetpack tensorrt cuda-toolkit-12-* 2>/dev/null || true
python3 --version

echo "== python environment (system TensorRT bindings are reused, not reinstalled)"
python3 -m venv --system-site-packages .venv
. .venv/bin/activate
pip install -U pip
pip install -e "foundation/shared[dev]" fastapi "uvicorn[standard]" pycuda
python3 -c "import tensorrt, cv2; print('tensorrt', tensorrt.__version__, 'opencv', cv2.__version__)"

echo "== engines (FP16, and INT8 calibrated on coco_calib300)"
mkdir -p artifacts/jetson
for size in 416 640; do
  /usr/src/tensorrt/bin/trtexec --onnx="artifacts/yolo26n_${size}_fp32.onnx" --fp16 \
    --saveEngine="artifacts/jetson/yolo26n_${size}_fp16.engine" --memPoolSize=workspace:2048
  python3 sentineledge/deploy/jetson/build_int8.py --onnx "artifacts/yolo26n_${size}_fp32.onnx" \
    --calib foundation/model-training/datasets/coco_calib300.txt --out "artifacts/jetson/yolo26n_${size}_int8.engine"
  python3 sentineledge/deploy/jetson/write_sidecar.py "artifacts/jetson/yolo26n_${size}_fp16.engine" "artifacts/yolo26n_${size}_fp32.onnx" fp16
  python3 sentineledge/deploy/jetson/write_sidecar.py "artifacts/jetson/yolo26n_${size}_int8.engine" "artifacts/yolo26n_${size}_fp32.onnx" int8
done

echo "== service"
sudo cp sentineledge/deploy/jetson/sentineledge.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sentineledge
echo "Done. Run sentineledge/deploy/bench.sh 'Jetson Orin Nano 8GB' to record benchmarks."
