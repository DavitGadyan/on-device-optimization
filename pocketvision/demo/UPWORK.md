# PocketVision: Upwork portfolio item

## Title (61 characters)

On-Device Object Detection Android App: YOLO26n, LiteRT, INT8

## Project description (563 characters, fits the 600 limit)

Android app that detects and counts objects fully on the phone, with no cloud. Kotlin, Jetpack Compose, CameraX and LiteRT run a YOLO26n model that I exported to FP32, FP16 and INT8. The INT8 model is 3.06 MB, 3.3x smaller than FP32, and keeps mAP50-95 at 0.411 against 0.417. Every export passed a parity test against PyTorch. The app picks the GPU, NNAPI or CPU delegate at runtime, and shows a fallback reason if one fails. A live pipeline strip times capture, letterbox, inference, decode and overlay for each frame. A built-in benchmark writes a JSON record.

## Longer description (for the case study / attachments)

- **Model pipeline:** YOLO26n (COCO) exported to ONNX FP32, LiteRT FP32 / FP16 / INT8 and NCNN, each with a SHA-256 sidecar. INT8 calibrated on 300 COCO images kept apart from the 500 evaluation images.
- **Measured accuracy** (500-image COCO val2017 subset, same split for every variant):

  | Variant | Size | mAP50 | mAP50-95 | Parity vs PyTorch (recall / IoU) |
  |---|---|---|---|---|
  | LiteRT FP32 | 9.97 MB | 0.582 | 0.417 | 1.000 / 1.000 |
  | LiteRT FP16 | 5.20 MB | 0.582 | 0.418 | 1.000 / 1.000 |
  | LiteRT INT8 | 3.06 MB | 0.574 | 0.411 | 0.937 / 0.950 |

- **Android app:** Kotlin, Jetpack Compose, CameraX (preview plus a 640x480 analysis stream, one frame in flight), LiteRT 1.4.2. Delegate selection GPU / NNAPI / CPU-XNNPACK with fallback reason shown. The app refuses an artifact whose checksum does not match. The letterbox and decode code is a Kotlin port that is unit-tested against the same vectors as the Python reference.
- **Product features:** live boxes with collision-free labels, per-class counts and filters, confidence slider, model and delegate switch at runtime, freeze frame, save annotated frame, session statistics, model card screen.
- **Measurement discipline:** the in-app benchmark (20 warm-up runs and 100 timed runs) writes the same JSON schema as the desktop tools. Numbers from the emulator are labelled as emulator results and are not shown as phone results.
- **Desktop twin:** a FastAPI and React web app that runs the same `.tflite` files in the browser for demos without a phone.

## Skills / tags

Android, Kotlin, Jetpack Compose, CameraX, TensorFlow Lite, LiteRT, On-Device AI, Edge AI, Model Quantization, Computer Vision, Object Detection, YOLO, PyTorch, ONNX

## Files

| File | Use |
|---|---|
| `pocketvision-android-emulator.mp4` | 60 s screen recording (upload as the project video) |
| `01-sample-detections.png` | Thumbnail / first image |
| `02-live-camera.png` | Live camera with detection |
| `03-pipeline-and-controls.png` | Per-stage timing strip, model and delegate switch |
| `04-variants-and-record.png` | Measured mAP per variant and the benchmark record |

**Note on the recording:** it was made on the Android emulator (Pixel 7 profile, API 34, x86_64) on an Intel MacBook, which was throttled. The latency figures in the video describe that emulator. Re-record on a physical phone for phone figures.
