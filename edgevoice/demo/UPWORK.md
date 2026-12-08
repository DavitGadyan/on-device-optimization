# EdgeVoice: Upwork portfolio item

## Title

Offline Voice Commands on Android: Whisper, ONNX Runtime, INT8

## Project description

Offline voice-command component for equipment. Silero VAD cuts speech, Whisper tiny.en runs on ONNX Runtime, and a fixed command grammar decides. Dangerous commands need a spoken "yes" within 10 seconds, and unclear speech does nothing. I built an Android app (Kotlin, Compose) and a browser twin. The INT8 model is 61.5 MB, a quarter of FP32. On 100 LibriSpeech utterances it scores 5.5 % WER against 5.1 % for FP32. All 24 test commands were recognised, and 16 other utterances caused no action. On a Galaxy S24 NPU the encoder runs in 21 ms.

## Longer description (case study)

- **Constraint:** commands must work with no network, and a misheard word must never stop a machine.
- **Design:** 16 kHz capture in 320 ms chunks, Silero VAD v5, Whisper tiny.en (encoder + decoder without KV cache), and a fixed grammar with explicit run, ask and ignore thresholds. The confirmation window counts from when the person starts speaking, so a slow device cannot expire a timely "yes". Kotlin ports of the log-mel features and the command layer are unit-tested against the Python reference.
- **Measured on the development machine** (Intel Core i5-1038NG7, ONNX Runtime CPU, 2 threads; 100 LibriSpeech test-clean utterances, 678 s; `docs/benchmark-results/edgevoice/`):

  | Model | Size | WER quiet | WER white noise 10 dB | WER babble 5 dB | Real-time factor |
  |---|---|---|---|---|---|
  | FP32 | 230.9 MB | 5.1 % | 11.9 % | 48.7 % | 0.252 |
  | INT8 | 61.5 MB | 5.5 % | 12.6 % | 51.7 % | 0.167 |

  Streaming at 320 ms chunks with VAD: the final transcript arrives 797 ms (median) after the end of speech with INT8, and 1,387 ms with FP32. Streaming RTF is 0.59 for INT8 and 1.03 for FP32, which is not real time on this CPU.
- **Optimisation findings:** INT8 conv layers do not load on Android ONNX Runtime (no ConvInteger kernel), so only MatMul, Gemm and Gather are quantised. That also cut the babble-noise loss from 65 % to 52 % WER. On weak hardware the app skips partial transcripts rather than queueing them.
- **Snapdragon NPU (Samsung Galaxy S24 through Qualcomm AI Hub, ONNX Runtime QNN execution provider):** every operator of both models ran on the NPU. Encoder 21.2 ms median for a 30 s window, decoder 1.9 ms per token. The app has a `qnn` flavour for this path. Accuracy on the NPU was not measured.

## Skills / tags

Speech Recognition, Whisper, ONNX Runtime, Qualcomm QNN, Android, Kotlin, Jetpack Compose, On-Device AI, Model Quantization, Voice Activity Detection, Python, FastAPI, React

## Files

| File | Use |
|---|---|
| `edgevoice-twin.mp4` | 60 s: browser microphone, commands, the confirmation flow, accuracy and streaming tables |
| `edgevoice-android-emulator.mp4` | 60 s: the Android app on the emulator running five spoken clips through the same pipeline |
| `01-transcript.png` | Thumbnail: transcript with decisions and the pipeline strip |
| `02-accuracy.png` | WER, noise and real-time factor per model |
| `03-streaming.png` | Chunk size and VAD comparison |
| `04-diagnostics-npu.png` | Runtime diagnostics and the Snapdragon NPU panel (recorded before the NPU run) |
| `01-transcript-android.png` | Android app after the command sequence |

The clips are spoken by macOS system voices, generated for this test set. The emulator run is slow (Whisper about 2.6 s per clip). It is labelled as an emulator result, not a phone result.
