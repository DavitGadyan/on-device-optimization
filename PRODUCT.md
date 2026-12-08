# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

The Android apps (PocketVision, EdgeVoice) are separate child apps with their own `android` platform record; they inherit everything else here.

## Stack

React + TypeScript + Vite in a pnpm workspace, sharing one `ui-kit` package; FastAPI backends in Docker (linux/amd64). Android apps are Kotlin + Jetpack Compose. Confirmed in the approved build plan.

## Users

- **Hiring engineers** (engineering managers, edge-ML and forward-deployed engineers) watching a short screen recording or a live screen-share. They are checking one thing: is this deployment real and measured, or a notebook with a skin on it.
- **Customer engineering teams** standing at the device (phone, Jetson, Raspberry Pi), using the app hands-on to judge an integration.

Recordings come first; hands-on use must still work.

## Product Purpose

Six independent on-device ML applications, each proving a model can be taken from checkpoint through export, quantization, device integration and measurement: PocketVision (phone visual inventory), SentinelEdge (safety and perimeter monitor), EdgeVoice (offline speech commands), LocalPilot (private local assistant), RoboInspect (robot-cell perception, simulation), AeroScan (drone inspection payload, simulation). Each has a desktop twin that runs the same exported model on a development machine.

Success: a viewer can tell within seconds what is running, on which hardware and runtime, at what precision, and how fast, and trusts those numbers.

## Positioning

Every performance number on screen is read from a recorded run on named hardware. What has not been measured says so instead of showing an estimate. A neighbouring portfolio cannot copy that without doing the measurements.

## Operating Context

- Inference runs fully offline on the target; no cloud call in the core path.
- Live camera, microphone, video or simulator feeds with overlays drawn on top.
- Benchmark records are JSON files under `docs/benchmark-results/`, stamped with device, OS, runtime version, precision, warm-up and run counts.
- Desktop twins capture camera and mic in the browser and are always labelled as twins; their numbers never sit in a device table.
- Workshops, warehouses and labs: screens are read at arm's length, sometimes on a phone in one hand.

## Capabilities and Constraints

- Terminology is fixed: LiteRT (TensorFlow Lite), ONNX Runtime, QNN Execution Provider, TensorRT, NCNN, FP32 / FP16 / INT8 / W8A16, median / p90 / p95, RTF, WER, mAP50, mAP50-95.
- Never claim "real-time", "NPU accelerated" or an FPS figure without a device record behind it.
- RoboInspect and AeroScan are simulation-only and carry safety notes: perception prototypes, not safety-rated or flight-critical systems.
- LocalPilot must say when it does not know, cite local sources, and require confirmation before any action.
- Model weights are not redistributed (Ultralytics AGPL-3.0); licence notes are visible where models are described.
- Undecided: the custom datasets for workshop tools (PocketVision) and PPE (SentinelEdge).

## Brand Commitments

Match davidgadyan.com. Recorded from the live site on 2026-12-07:

- Typeface: Rubik (300 to 700) for everything.
- Achromatic ink scale: `#212121`, `#2b2c2f`, `#313131`, `#333`, `#4d4d4d`, `#6f6f6f`, `#999`, `#cfcfcf`, `#e6e6e6`; paper `#fff`, `#fafafa`, `#f6f6f6`.
- One accent, green `#1faa55`, used as small status dots; focus yellow `#ffd600`.
- Section titles: bold, uppercase, widely tracked, with a short thick rule above.
- Buttons: square corners, 2px outline, uppercase tracked label.
- Cards: 16px radius, soft low shadow; dark charcoal header bar over white content.
- Owner name: David Gadyan, "Forward Deployed Engineer".

## Evidence on Hand

- Spec: `edge_ai_on_device_portfolio_spec_v3.md`.
- Hardware owned: Android phone, Jetson Orin Nano, Raspberry Pi 4, Intel Mac (twin host); Qualcomm AI Hub for hosted Snapdragon runs.
- No benchmark records exist yet. Until they do, tables show "not yet measured". No testimonials, customers or logos to show; none may be invented.

## Product Principles

1. Measured or absent: a number without a record is not shown.
2. Say what is running: model, runtime, provider, precision and device are always one glance away.
3. The feed is the subject: overlays and panels serve the camera, waveform or map, never cover it.
4. Twin is not device: the two are never visually confusable.
5. Honest limits: fallbacks, unsupported operators and simulation-only status are stated in the UI, not buried in docs.

## Accessibility & Inclusion

WCAG 2.2 AA contrast for text and controls; status never carried by colour alone (dot plus label); full keyboard operation on web; reduced-motion respected.
