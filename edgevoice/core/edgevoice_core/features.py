"""Whisper log-mel features in numpy (the reference the Kotlin port is tested against).

Same as openai/whisper: 16 kHz, 30 s window, n_fft 400, hop 160, periodic Hann, centred reflect padding,
power spectrum, 80 mel bands, log10 clamped at 1e-10, dynamic range 8, then (x + 4) / 4.
"""

from __future__ import annotations

import numpy as np

SAMPLE_RATE = 16000
N_FFT = 400
HOP = 160
N_SAMPLES = 30 * SAMPLE_RATE
N_FRAMES = N_SAMPLES // HOP  # 3000
_WINDOW = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)


def pad_or_trim(audio: np.ndarray, length: int = N_SAMPLES) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32)
    if audio.shape[0] >= length:
        return audio[:length]
    return np.pad(audio, (0, length - audio.shape[0]))


def log_mel(audio: np.ndarray, filters: np.ndarray) -> np.ndarray:
    """(n,) float32 at 16 kHz -> (80, 3000) float32. ``filters`` is (80, 201)."""
    x = pad_or_trim(audio)
    x = np.pad(x, (N_FFT // 2, N_FFT // 2), mode="reflect")
    n = 1 + (x.shape[0] - N_FFT) // HOP
    frames = np.lib.stride_tricks.as_strided(x, shape=(n, N_FFT), strides=(x.strides[0] * HOP, x.strides[0]))
    spec = np.fft.rfft(frames * _WINDOW, axis=1)
    power = (spec.real ** 2 + spec.imag ** 2).astype(np.float32)[:-1]  # drop the last frame, as Whisper does
    mel = filters @ power.T
    logm = np.log10(np.maximum(mel, 1e-10))
    logm = np.maximum(logm, logm.max() - 8.0)
    return ((logm + 4.0) / 4.0).astype(np.float32)
