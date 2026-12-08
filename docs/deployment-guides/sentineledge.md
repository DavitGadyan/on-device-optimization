# SentinelEdge deployment guide

Targets: **Jetson Orin Nano** (TensorRT, primary) and **Raspberry Pi 4** (NCNN on the CPU, low-cost). The original Jetson Nano is a legacy compatibility target only and is not covered here.

## Prerequisites

| | Jetson Orin Nano | Raspberry Pi 4 |
|---|---|---|
| OS | JetPack 6.x (record the exact L4T release printed by `setup.sh`) | Raspberry Pi OS 64-bit (Bookworm) |
| Runtime | TensorRT from JetPack; engines built on the device | NCNN Python package; models exported on the dev machine |
| Model | `yolo26n_{416,640}` FP16 and INT8 engines | `yolo26n_{320,416}_fp32_ncnn_model` |
| Cameras | USB, CSI (GStreamer), or RTSP | USB or RTSP; keep 1 stream at 320–416 px |
| Cooling | Stock fan | Heatsink and fan; check `vcgencmd get_throttled` |

## Steps

1. Copy the repo (no models in git): `rsync -a --exclude node_modules --exclude 'foundation/model-training/datasets/cache' ./ user@device:~/edge-portfolio/`, then copy `artifacts/` with the sidecars.
2. Jetson: `sentineledge/deploy/jetson/setup.sh`. It prints the JetPack, CUDA and TensorRT versions, builds FP16 and INT8 engines with `trtexec` and the INT8 calibrator (coco_calib300), writes the sidecars, and installs the systemd service.
3. Pi: export NCNN on the dev machine (`foundation/scripts/export_models.sh --formats ncnn --imgsz 320 416`), copy it, then `sentineledge/deploy/pi/setup.sh`.
4. Site config: copy `sentineledge/configs/demo.json` to `site.json`, set each camera `source` (for example `rtsp://user:pass@10.0.0.20/stream2` or `usb:0`) and `model` (`artifacts/jetson/yolo26n_416_fp16.engine` or `artifacts/yolo26n_320_fp32_ncnn_model`), then set `SITE_CONFIG` in the service.
5. Record benchmarks on the device: `sentineledge/deploy/bench.sh "Jetson Orin Nano 8GB"`. Copy `docs/benchmark-results/sentineledge/<device>/` back; the dashboard picks the records up.
6. Offline check: unplug the uplink, walk through a zone, and confirm the event and snapshot in the dashboard (served on the device at port 8102 for the API; build the dashboard with `pnpm --filter @edge/sentineledge-dashboard build` and serve `dist/`).

## Troubleshooting

- **No frames, status "reconnecting"**: the agent retries with backoff up to 30 s. Check the RTSP URL with `ffprobe`; use the camera's substream (720p or lower).
- **Engine fails to load**: it was built for another JetPack or TensorRT. Rebuild on the device; never copy engines between boards.
- **Pi frame rate drops after minutes**: thermal throttling. The record's `throttling_observed` shows it; lower `max_fps` or the input size.
- **Repeated alerts for one person**: identity switched in the IoU tracker. Raise `cooldown_s`, or lower the frame skip by raising `max_fps`.
