import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meetingscribe import transcribe


def test_custom_backend_makes_one_segment(tmp_path, monkeypatch):
    audio = tmp_path / "clip.wav"
    audio.write_text("你好，我们开始吧", encoding="utf-8")
    monkeypatch.setenv("MEETING_SCRIBE_TRANSCRIBE_CMD", "cat")
    segments = transcribe.transcribe_segments(str(audio), backend="custom")
    assert len(segments) == 1
    assert segments[0].text == "你好，我们开始吧"
    assert transcribe.transcribe(str(audio), backend="custom") == "你好，我们开始吧"


def test_whisper_cli_needs_model(tmp_path):
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"fake")
    try:
        transcribe.transcribe_segments(str(audio), backend="whisper-cli")
    except transcribe.ScribeError as error:
        assert "模型" in str(error)
    else:
        raise AssertionError("should require a model")
