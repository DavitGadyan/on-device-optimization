# SentinelEdge: industrial safety and perimeter monitor

Local video analytics for a workshop, warehouse or restricted area. Each camera is read, people and vehicles are detected and tracked, and site rules raise events: restricted-zone intrusion, tripwire crossing with direction, dwell time, occupancy over a limit, and PPE (when a PPE model is loaded). Events and snapshots are stored locally; a dashboard and a REST API read them. **No internet is needed**: the agent container has no network interface at all.

![dashboard](demo/01-live-dashboard.png)

## Architecture

```
camera (RTSP / USB / file) ──► edge-agent ──────────────────────────────► SQLite events + JPEG snapshots
                               ingest → detect → track → rules → event        │  (retention policy)
                               (one thread per camera, frame cap per camera)   ▼
                               live/<camera>.jpg + .json  ─────────────► local API (FastAPI :8102) ─► dashboard (React)
                               configs/*.json  ◄──── zone editor (PUT) ──┘        health · cameras · events · snapshots
                                                                                  · MJPEG · zones · metrics · benchmarks
```

| Part | Path | Notes |
|---|---|---|
| Edge agent | `edge-agent/sentinel_agent/` | `ingest` (reconnect with backoff, real-time file replay), `tracker` (IoU, track ids), `rules` (zones, tripwires, dwell, occupancy, PPE, cooldown dedupe), `store` (SQLite + retention), `pipeline` (per-stage timing) |
| Local API | `api/sentinel_api/app.py` | `/api/health`, `/api/cameras`, `/api/live/{cam}`, `/api/frame/{cam}.jpg`, `/api/stream/{cam}` (MJPEG), `/api/events`, `/api/events/summary`, `/api/events/{id}/snapshot`, `/api/config`, `PUT /api/config/cameras/{cam}`, `/api/metrics`, `/api/benchmarks` |
| Dashboard | `dashboard/` | live feed with zones, occupancy, event timeline, pipeline strip, event log, zone editor, machine performance, cross-device table |
| Detector | `foundation/shared` adapters | ONNX Runtime (desktop twin), TensorRT (Jetson), NCNN (Raspberry Pi 4); same pre/postprocessing everywhere |
| Deploy | `deploy/jetson`, `deploy/pi`, `deploy/bench.sh` | on-device engine build, systemd service, device benchmark recording |
| PPE model | `training/ppe_finetune.ipynb` | Colab fine-tune on Construction-PPE; the PPE rule reports "inactive" until such a model is loaded |

## Run the desktop twin

```sh
sentineledge/data/clips/get_clips.sh                      # two Pexels clips, replayed as live cameras
foundation/scripts/dc --profile sentineledge build
foundation/scripts/dc --profile sentineledge up -d        # agent (no network) + API on 127.0.0.1:8102
pnpm --filter @edge/sentineledge-dashboard dev            # dashboard on http://127.0.0.1:5102
```

Tests: `docker run --rm -v "$PWD":/work -w /work edge-portfolio/sentineledge pytest sentineledge`.

## Measurements

`sentineledge/benchmarks/run_twin.sh` records the desktop-twin set: parity and mAP per input size (320 / 416 / 640), model-only latency per size, and an end-to-end run with both streams. Records land in `docs/benchmark-results/sentineledge/` and fill the dashboard's cross-device table. Jetson Orin Nano and Raspberry Pi 4 rows stay "not yet measured" until `deploy/bench.sh` is run on those boards (see [the deployment guide](../docs/deployment-guides/sentineledge.md)).

## Limits

- COCO model: people and vehicles only. Forklifts are not a COCO class; PPE needs the fine-tuned model.
- The tracker is IoU-only. Identity can switch when people cross or the frame rate drops; dwell and cooldowns are per track, so a switch can repeat an alert.
- Zone membership uses the bottom centre of the box (feet). A camera mounted very high or a person behind an object can misplace it.
- This is a monitoring prototype, not a certified safety system. It does not replace interlocks, light curtains or safety-rated scanners.

Footage: [Pexels 4281405](https://www.pexels.com/video/men-working-in-a-warehouse-4281405/) and [Pexels 6079431](https://www.pexels.com/video/a-man-walking-inside-a-warehouse-6079431/), Pexels licence. Not redistributed in this repository.
