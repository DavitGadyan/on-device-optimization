# Edge AI portfolio: on-device ML deployment

Six applications that take a model from checkpoint through export, quantisation, device integration and measurement, each with its own UI and a desktop twin that runs the same exported model on a development machine.

Specification: [`edge_ai_on_device_portfolio_spec_v3.md`](edge_ai_on_device_portfolio_spec_v3.md).

## Status

| Milestone | Project | State |
|---|---|---|
| M0 | Shared foundation: contracts, export pipeline, benchmark harness, UI kit, CI | in progress |
| M1 | PocketVision: Android visual inventory (LiteRT) | desktop twin built; Android app not started |
| M2 | SentinelEdge: Jetson TensorRT + Raspberry Pi NCNN safety monitor | not started |
| M3 | EdgeVoice: offline speech, ONNX Runtime + QNN | not started |
| M4 | LocalPilot: private local assistant (llama.cpp, RAG) | not started |
| M5 | RoboInspect: robot-cell perception (ROS 2, simulation only) | not started |
| M6 | AeroScan: drone inspection payload (PX4 SITL, simulation only) | not started |
| M7 | Portfolio page, case studies, model cards, guides | not started |

No device benchmark has been recorded yet. Every table that would hold one reads "not yet measured" until a run on the named hardware exists.

## Ground rules

- **Measured or absent.** Every performance number comes from a recorded run on named hardware ([methodology](docs/benchmarking-methodology.md)).
- **Twin is not device.** Desktop-twin results are stored and shown separately and never fill a device table.
- **No weights in git.** Ultralytics YOLO is AGPL-3.0; scripts download and export the models, and each artifact gets a sidecar with its checksum.
- **Simulation is labelled.** RoboInspect and AeroScan are perception prototypes, not safety-rated or flight-critical systems.

## Layout

```
foundation/shared/                  inference contract, pre/postprocessing, benchmark harness, JSON Schemas, test vectors
foundation/model-training/          export + parity + accuracy pipeline (Docker), frozen dataset splits
foundation/ui-kit/                  shared React components and design tokens
pocketvision/    twin/ (FastAPI + React)   app/ (Kotlin, CameraX, LiteRT; M1)
docs/                    methodology, hardware matrix, architecture, benchmark results
foundation/scripts/                 dc (compose wrapper), export_models.sh, validate_exports.sh
```

## Quick start

Requirements: Docker, Node 22, pnpm. Everything Python runs in linux/amd64 containers, so it also works on an Intel Mac where current PyTorch and TensorFlow wheels are no longer published.

```sh
# 1. Export the model to ONNX, LiteRT (FP32 / FP16 / INT8) and NCNN, then check it
foundation/scripts/dc --profile tools build toolchain
foundation/scripts/dc --profile tools run --rm toolchain python foundation/model-training/datasets/prepare_coco_subset.py
foundation/scripts/export_models.sh --imgsz 640
foundation/scripts/validate_exports.sh                     # output parity against PyTorch
foundation/scripts/dc --profile tools run --rm toolchain python foundation/model-training/export/evaluate.py --with-reference

# 2. Run the PocketVision desktop twin
cp .env.example .env                            # names the machine twin records are stamped with
foundation/scripts/dc up -d pocketvision-twin              # backend on 127.0.0.1:8101
pnpm install
pnpm --filter @edge/pocketvision-twin dev       # http://localhost:5101
```

The twin opens on a sample image. "Start camera" uses the browser's camera; frames go to the local container and nowhere else.

## Tests

```sh
foundation/scripts/dc --profile tools run --rm toolchain python -m pytest foundation/shared/tests -q
pnpm typecheck && pnpm test
```
