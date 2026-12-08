import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edgevoice_core.intents import CommandSession, match, normalise  # noqa: E402


def test_normalise_strips_fillers_and_numbers():
    assert normalise("Okay, please COUNT the boxes now!") == "count boxes"
    assert normalise("camera two") == "camera 2"


def test_exact_commands_match_with_full_confidence():
    for text, name in [("Start recording.", "start_recording"), ("Show the last inspection", "show_last_inspection"),
                       ("count the boxes", "count_boxes"), ("Translate this sentence.", "translate_sentence")]:
        m = match(text)
        assert m.intent and m.intent.name == name and m.confidence == 1.0


def test_asr_slips_still_match():
    # Whisper tiny often drops or bends a word.
    assert match("show the last inspections").intent.name == "show_last_inspection"
    assert match("count the box").intent.name == "count_boxes"


def test_unrelated_speech_takes_no_action():
    s = CommandSession()
    d = s.handle("the weather is nice today")
    assert d.kind == "ignored" and d.intent is None


def test_destructive_command_needs_confirmation_within_window():
    s = CommandSession()
    assert s.handle("stop the process", now=0).kind == "confirm"
    assert s.handle("yes", now=3).kind == "run"
    assert s.handle("stop the process", now=10).kind == "confirm"
    assert s.handle("yes", now=25).kind == "nothing_pending"  # window expired: no action


def test_cancel_and_stray_yes():
    s = CommandSession()
    assert s.handle("yes", now=0).kind == "nothing_pending"
    s.handle("stop the process", now=1)
    assert s.handle("cancel", now=2).kind == "cancelled"


def test_ambiguous_partial_asks_to_clarify():
    s = CommandSession()
    d = s.handle("stop", now=0)  # stop recording or stop the process?
    assert d.kind in ("clarify", "ignored")


def test_slow_transcription_does_not_expire_a_timely_yes():
    s = CommandSession()
    assert s.handle("stop the process", now=100).kind == "confirm"  # prompt shown at t=100
    # "yes" started at t=104 but its transcript only arrived at t=125 on a slow device
    assert s.handle("yes", now=125, spoken_at=104).kind == "run"
