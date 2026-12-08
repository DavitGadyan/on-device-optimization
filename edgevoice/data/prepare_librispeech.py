"""Frozen WER test set: 100 utterances from LibriSpeech test-clean (CC BY 4.0), chosen once with seed 2026.

    python edgevoice/data/prepare_librispeech.py

Writes edgevoice/data/librispeech_test_clean_100.json (committed: ids, transcripts, durations) and caches the
audio as 16 kHz WAV under edgevoice/data/cache/ (not committed). A second, disjoint list of 40 utterances is
kept for the babble-noise mixtures, so noise never contains the speech being scored.
"""

from __future__ import annotations

import json
import random
import tarfile
import urllib.request
from pathlib import Path

import soundfile as sf

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
URL = "https://www.openslr.org/resources/12/test-clean.tar.gz"
LIST = HERE / "librispeech_test_clean_100.json"


def main() -> None:
    CACHE.mkdir(exist_ok=True)
    tgz = CACHE / "test-clean.tar.gz"
    root = CACHE / "LibriSpeech/test-clean"
    if not root.exists():
        if not tgz.exists():
            print("downloading", URL)
            urllib.request.urlretrieve(URL, tgz)
        with tarfile.open(tgz) as t:
            t.extractall(CACHE, filter="data")
    utts = []
    for trans in sorted(root.glob("*/*/*.trans.txt")):
        for line in trans.read_text().splitlines():
            uid, text = line.split(" ", 1)
            utts.append((uid, text, trans.parent / f"{uid}.flac"))
    # Keep utterances of 2..15 s: the length of spoken commands and short dictation, inside Whisper's 30 s window.
    sized = []
    for uid, text, path in utts:
        info = sf.info(path)
        if 2.0 <= info.duration <= 15.0:
            sized.append((uid, text, path, info.duration))
    rng = random.Random(2026)
    rng.shuffle(sized)
    test, babble = sized[:100], sized[100:140]
    test_speakers = {u.split("-")[0] for u, *_ in test}
    babble = [b for b in sized[100:] if b[0].split("-")[0] not in test_speakers][:40]
    out = {"source": "LibriSpeech test-clean, https://www.openslr.org/12 (CC BY 4.0)", "seed": 2026, "test": [], "babble": []}
    for key, items in (("test", test), ("babble", babble)):
        for uid, text, path, dur in sorted(items):
            data, sr = sf.read(path, dtype="float32")
            assert sr == 16000
            sf.write(CACHE / f"{uid}.wav", data, 16000, subtype="PCM_16")
            out[key].append({"id": uid, "text": text, "duration_s": round(dur, 3)})
    LIST.write_text(json.dumps(out, indent=1))
    print(f"test {len(out['test'])} utterances, {sum(x['duration_s'] for x in out['test']):.0f} s; babble {len(out['babble'])}")


if __name__ == "__main__":
    main()
