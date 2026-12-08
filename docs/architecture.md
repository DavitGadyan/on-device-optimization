# Architecture

## One contract, many runtimes

Every deployment adapter implements the same interface (`foundation/shared/edge_shared/adapter.py`):

```
load_model(model_artifact, runtime_config)   warmup(iterations)   infer(input_tensor)
get_runtime_info()                           get_device_metrics() close()
```

and every inference returns the same `InferenceResult`: model name and version, runtime, device, precision, input shape, per-stage latency (preprocess, inference, postprocess), detections, timestamp. Adapters exist for ONNX Runtime, LiteRT, NCNN and TensorRT; the Android apps mirror the interface in Kotlin.

Preprocessing (letterbox, tensor layout, quantised input) and postprocessing (head decode, NMS, mapping boxes back to frame pixels) live once in `foundation/shared/edge_shared` and are used by every Python runtime. The Kotlin and TypeScript ports are tested against the same vectors.

## From checkpoint to artifact

```
checkpoint ──export──▶ artifact + sidecar (.meta.json: I/O layout, head type, precision, checksum, exporter versions, licence)
                │
                ├─ parity   : same tensor through PyTorch and the artifact, detections compared
                ├─ accuracy : mAP on the frozen split, one AccuracyRecord per artifact
                └─ benchmark: on the device, one BenchmarkRecord per run
```

Sidecar fields are read back from the exported file (input shape, layout, dtype, whether boxes come out normalised), not assumed from the exporter's documentation. An adapter refuses to load an artifact whose checksum no longer matches its sidecar.

## Applications

Each project is its own application with its own UI. They share the contract, the benchmark record format and the UI kit, not a runtime process.

**Desktop twins** pair a FastAPI backend in a container with a React page on the host. The browser captures camera or microphone and streams to the backend, which runs the same artifact through the shared adapter. Twin results are labelled and stored as twin results.

## UI

`ui-kit` holds the design tokens and components used by every web UI: the identity bar (what is running), the feed stage with mapped detection boxes, the pipeline strip (each stage of the frame's journey with its latency), counts, and benchmark tables whose empty state is "not yet measured". The visual system follows davidgadyan.com.
