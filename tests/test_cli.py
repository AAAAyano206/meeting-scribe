import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meetingscribe.cli import main

TRANSCRIPT = """张三: 今天主要聊发布节奏。
李四: 我来负责补测试，周三前给结果。
张三: 需要确认灰度名单。
李四: TODO: 找运维要机器清单 @王五
张三: 那就这么定了，下周发。
"""


def make_transcript(tmp_path):
    path = tmp_path / "meeting.txt"
    path.write_text(TRANSCRIPT, encoding="utf-8")
    return path


def test_digest_to_file(tmp_path, capsys):
    source = make_transcript(tmp_path)
    out = tmp_path / "minutes.md"
    assert main(["digest", str(source), "-o", str(out), "--title", "发布周会"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "# 发布周会" in text and "## 待办" in text and "- [ ]" in text
    assert "纪要写好了" in capsys.readouterr().out


def test_todos_and_json(tmp_path, capsys):
    source = make_transcript(tmp_path)
    assert main(["todos", str(source)]) == 0
    out = capsys.readouterr().out
    assert "- [ ]" in out and "@王五" in out
    assert main(["todos", str(source), "--json"]) == 0
    assert '"assignee"' in capsys.readouterr().out


def test_speakers(tmp_path, capsys):
    source = make_transcript(tmp_path)
    assert main(["speakers", str(source)]) == 0
    out = capsys.readouterr().out
    assert "张三" in out and "李四" in out


def test_summarize(tmp_path, capsys):
    source = make_transcript(tmp_path)
    assert main(["summarize", str(source), "-n", "2"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("- ")]
    assert 1 <= len(lines) <= 2


def test_transcribe_with_custom_command(tmp_path, monkeypatch, capsys):
    audio = tmp_path / "fake.m4a"
    audio.write_text("张三: 这是转写结果。\n", encoding="utf-8")
    monkeypatch.setenv("MEETING_SCRIBE_TRANSCRIBE_CMD", "cat")
    assert main(["transcribe", str(audio)]) == 0
    assert "这是转写结果" in capsys.readouterr().out


def test_digest_audio_uses_custom_transcriber(tmp_path, monkeypatch, capsys):
    audio = tmp_path / "fake.wav"
    audio.write_text(TRANSCRIPT, encoding="utf-8")
    monkeypatch.setenv("MEETING_SCRIBE_TRANSCRIBE_CMD", "cat")
    assert main(["digest", str(audio)]) == 0
    out = capsys.readouterr().out
    assert "## 待办" in out


def test_errors(tmp_path, capsys):
    assert main(["digest", str(tmp_path / "nope.txt")]) == 2
    assert "找不到文件" in capsys.readouterr().err


def test_version():
    try:
        main(["--version"])
    except SystemExit:
        pass
