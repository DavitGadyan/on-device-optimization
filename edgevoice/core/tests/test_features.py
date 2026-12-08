import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edgevoice_core.features import N_FRAMES, log_mel, pad_or_trim  # noqa: E402

ART = Path(__file__).resolve().parents[3] / "artifacts/edgevoice"


def test_pad_or_trim():
    assert pad_or_trim(np.ones(10)).shape == (480000,)
    assert pad_or_trim(np.ones(500000)).shape == (480000,)


@pytest.mark.skipif(not (ART / "mel_filters_80x201.npy").exists(), reason="run edgevoice/models/export_whisper.py first")
def test_matches_huggingface_feature_extractor():
    transformers = pytest.importorskip("transformers")
    fe = transformers.WhisperFeatureExtractor.from_pretrained("openai/whisper-tiny.en")
    rng = np.random.default_rng(0)
    t = np.arange(16000 * 3) / 16000
    audio = (0.3 * np.sin(2 * np.pi * 440 * t) + 0.05 * rng.standard_normal(t.shape)).astype(np.float32)
    ours = log_mel(audio, np.load(ART / "mel_filters_80x201.npy"))
    ref = fe(audio, sampling_rate=16000, return_tensors="np").input_features[0]
    assert ours.shape == (80, N_FRAMES)
    assert np.abs(ours - ref).max() < 1e-3
