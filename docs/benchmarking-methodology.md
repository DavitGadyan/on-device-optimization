# Benchmarking methodology

One rule sits above the rest: **every performance number in this repository comes from a recorded run on named hardware.** Nothing is estimated, extrapolated or copied from a vendor page. A value that has not been measured is stored as `null` and shown as "not yet measured".

## Three kinds of record

| Record | Where | What it describes |
|---|---|---|
| Benchmark | `docs/benchmark-results/<project>/` | Latency and throughput of one artifact on one device. Schema: `foundation/shared/schemas/BenchmarkRecord.schema.json`. |
| Accuracy | `docs/benchmark-results/accuracy/` | mAP of one artifact on the frozen evaluation split. A property of the artifact, not of a device. |
| Parity | `docs/benchmark-results/parity/` | Whether each exported artifact reproduces the PyTorch reference's detections. |

Benchmark and accuracy records are joined on the artifact's SHA-256, so a latency number can never be paired with the accuracy of a different file.

## What a benchmark record holds

Device, SoC, RAM, OS and build; runtime, runtime version and execution provider; thread count; model, version, precision and artifact checksum; input description; warm-up and measured iteration counts; median, p90 and p95 latency; throughput; peak memory; start and end temperature; whether throttling was observed; free-text ambient notes.

Three kinds of run:

- **model_only**: the runtime call alone, on a fixed input tensor.
- **end_to_end**: capture to result, including pre and postprocessing, measured inside the application.
- **sustained**: a run of fixed duration (5 to 10 minutes) to expose thermal throttling.

## Running one

```sh
# on the device, or in the toolchain container for a twin run
edge-bench artifacts/yolo26n_640_fp32.onnx --project sentineledge --warmup 20 --runs 200
edge-bench artifacts/yolo26n_640_fp32_ncnn_model --project sentineledge --duration 600 --threads 4 \
  --device-name "Raspberry Pi 4 Model B 4GB" --ambient "22 C room, passive heatsink"
```

Warm-up iterations are excluded and their count is recorded. Percentiles use linear interpolation (the `numpy.percentile` default); the web UIs use the same definition.

## Fair comparisons

When two runtimes or devices are compared, these are held constant and stated: checkpoint, input resolution, preprocessing, precision where comparable, warm-up and run count, thread count, batch size, power mode and cooling. Where two runtimes necessarily use different kernels or quantisation schemes, the table says so rather than presenting them as equivalent.

Every runtime goes through the same preprocessing and postprocessing (`foundation/shared/edge_shared`), and the Kotlin and TypeScript ports are checked against the same test vectors (`foundation/shared/tests/vectors`).

## Desktop twin is not a device

Each project has a desktop twin that runs the same exported model on a development machine. Twin records carry `is_desktop_twin: true`, are stored under `<project>/twin/`, are stamped with the development machine's name, and are never placed in a device table. In the PocketVision twin the browser-to-container hop is measured and reported separately, because the phone has no such hop.

## Accuracy

All vision variants are scored with the same validator and settings on `coco_eval500`, a frozen 500-image subset of COCO val2017 (`foundation/model-training/datasets/coco_eval500.txt`). INT8 calibration uses a disjoint 300-image subset (`coco_calib300.txt`). A 500-image subset is noisier than the full 5000-image set, so small mAP differences between variants should not be over-read; the full set can be substituted by editing the dataset script.

## Claims the records must support

"Real-time", "NPU accelerated" and any FPS figure are used only when a device record demonstrates them. For NPU claims the record must also show operator placement: a model that loads through an accelerated provider but falls back to CPU for most of the graph is reported as such.
