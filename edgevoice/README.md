# EdgeVoice: offline speech commands and transcription

A voice component for hardware products that works with no network. Speech is cut into utterances by Silero VAD, transcribed by Whisper tiny.en on ONNX Runtime, and matched against a small command grammar. A command runs only when the match is clear; "stop the process" also needs a spoken "yes" within 10 seconds. Everything else is shown and ignored.

![twin](demo/01-transcript.png)

## Parts

| Part | Path | Notes |
|---|---|---|
| Models | `models/export_whisper.py` | Whisper tiny.en (MIT) to ONNX: encoder + no-KV-cache decoder, FP32 and dynamic INT8; Silero VAD v5 (MIT); tokenizer byte table and mel filters so the apps need no Python |
| Core | `core/edgevoice_core/` | `features` (log-mel, matches the Hugging Face extractor), `vad` (Silero + segmenter), `asr` (greedy decoding), `stream` (partials and finals from chunked audio), `intents` (grammar, confidence, confirmation) |
| Android | `android/` | Kotlin + Compose. AudioRecord at 16 kHz, Kotlin ports of the mel, VAD, decoder and command layer (tested against the Python vectors). Flavors: `cpu` (any phone, emulator) and `qnn` (ONNX Runtime QNN execution provider, arm64 Snapdragon) |
| Desktop twin | `twin/` | browser microphone (AudioWorklet, 16 kHz PCM16) over a WebSocket to the same core in Docker; transcript, decisions, pipeline strip, accuracy tables, diagnostics |
| Evaluation | `benchmarks/evaluate.py` | WER on 100 frozen LibriSpeech test-clean utterances, quiet and with noise, streaming latency by chunk size and with VAD on/off, command accuracy on 40 spoken clips |
| Snapdragon NPU | `models/qnn_aihub.py` | compiles and profiles the same ONNX files on a hosted Snapdragon phone through Qualcomm AI Hub; records latency and the share of operators that ran on the NPU. Galaxy S24: encoder 21.2 ms, decoder 1.9 ms per token, 100 % of operators on the NPU (`docs/model-cards/whisper-tiny-en.md`) |

## Run

```sh
foundation/scripts/dc --profile edgevoice build
foundation/scripts/dc --profile tools run --rm edgevoice-tools python edgevoice/models/export_whisper.py
foundation/scripts/dc --profile tools run --rm edgevoice-tools python edgevoice/data/prepare_librispeech.py
foundation/scripts/dc --profile edgevoice up -d                    # twin backend on 127.0.0.1:8103
pnpm --filter @edge/edgevoice-twin dev                             # http://127.0.0.1:5103
foundation/scripts/dc --profile tools run --rm edgevoice-tools python edgevoice/benchmarks/evaluate.py
```

Android: `cd edgevoice/android && ./gradlew assembleCpuRelease` (or `assembleQnnRelease` for a Snapdragon phone).

## Design notes

- **No KV cache in the decoder.** One static graph is easier to port to Kotlin and to compile for an NPU. Commands are a few tokens, so recomputing the prefix costs little; long dictation pays more. The records show the cost.
- **The encoder always sees 30 s.** Whisper pads every input to 30 s, so a 1 s command costs the same encoder time as a 29 s one. A streaming ASR model would avoid this; it is the main reason the real-time factor is high on short utterances.
- **NPU claims need a profile.** A model that loads with the QNN provider is not proof that it runs on the NPU. The AI Hub record stores which unit ran each operator.
- **Translation is refused.** Whisper tiny.en is English-only; the command answers with that reason instead of guessing.

## Limits

English only. The command test set uses synthetic voices (macOS `say`), not recorded people. The noise test uses mixed white noise and babble, not recorded rooms. Emulator and desktop numbers are not phone numbers.
