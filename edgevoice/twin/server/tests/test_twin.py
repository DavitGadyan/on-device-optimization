import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "edgevoice/core"), str(ROOT / "edgevoice/twin/server")]

from app import Actions  # noqa: E402


def test_actions_are_deterministic_and_honest():
    a = Actions()
    assert a.run("stop_recording") == "Nothing is being recorded."
    assert a.run("start_recording").startswith("Recording started")
    assert a.run("start_recording") == "Already recording."
    assert "English-only" in a.run("translate_sentence")
    assert a.run("stop_process").startswith("Process stopped") and a.process == "stopped"
