# SentinelEdge: Upwork portfolio item

## Title

Edge AI Safety Camera Monitor: Offline YOLO, Zones and Alerts

## Project description

Offline video analytics for warehouses and workshops. A local agent reads each camera, detects people and vehicles with YOLO26n, tracks them, and raises events for restricted-zone intrusion, tripwire crossing, dwell time and occupancy limits. Events and snapshots stay in SQLite on site, with no internet. A FastAPI service and a React dashboard show the live feed, zone editor, event log and machine load. I measured 320, 416 and 640 px exports for accuracy and speed. Jetson TensorRT and Raspberry Pi NCNN deploy scripts are included.

## Longer description (case study)

- **Constraint:** sites need alerts when the uplink is down, on cheap hardware, and a person in a forbidden area must raise one event, not one per frame.
- **Design:** one thread per camera (ingest with reconnect and real-time replay, detect, IoU tracker, rules, event). Zones use the person's feet, not the box centre. A cooldown per track and rule removes repeat alerts. The agent container runs with no network interface at all. Zones are drawn in the dashboard and applied live without a restart.
- **Measured on the development machine** (Intel Core i5-1038NG7, ONNX Runtime CPU in Docker, 2 threads; records in `docs/benchmark-results/sentineledge/twin/`):

  | Input | mAP50-95 (500 COCO val images) | Model-only median | p95 |
  |---|---|---|---|
  | 320 px | 0.322 | 65.6 ms | 221.1 ms |
  | 416 px | 0.361 | 71.8 ms | 152.1 ms |
  | 640 px | 0.417 | 156.5 ms | 326.9 ms |

  End to end at 416 px with two camera streams at once: 124.0 ms and 146.7 ms median per frame (ingest to rules). All exports pass parity against PyTorch (recall 1.000, IoU 1.000).
- **Trade-off:** 416 px keeps 86 % of the 640 px mAP50-95 at 46 % of its model-only latency, so the twin runs two streams at 416 px. Jetson Orin Nano (TensorRT FP16/INT8, engines built on the device) and Raspberry Pi 4 (NCNN) rows stay "not yet measured" until the deploy scripts run on those boards.
- **Robustness:** reconnect with backoff, a supervised camera loop that recovers from errors, event store safe across camera threads, retention policy, and 14 unit and API tests.

## Skills / tags

Computer Vision, Edge AI, YOLO, Object Tracking, ONNX Runtime, TensorRT, NVIDIA Jetson, Raspberry Pi, NCNN, Python, FastAPI, React, SQLite, Docker, Video Analytics

## Files

| File | Use |
|---|---|
| `sentineledge-dashboard.mp4` | 60 s screen recording of the dashboard (upload as the project video) |
| `01-live-dashboard.png` | Thumbnail: live feed with zones, occupancy and events |
| `02-event-log.png` | Event log with snapshots and frame-to-event latency |
| `03-zone-editor.png` | Drawing a new zone on the camera frame |
| `04-cross-device.png` | Same model across hardware classes, measured rows only |

Footage: Pexels clips 4281405 and 6079431 (Pexels licence), replayed as live cameras.
