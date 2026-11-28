import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meetingscribe import parsing

SRT = """1
00:00:01,000 --> 00:00:04,000
张三: 今天主要聊一下发布节奏。

2
00:00:04,500 --> 00:00:08,000
李四: 我觉得下周可以发，但需要先补测试。

3
00:00:08,500 --> 00:00:12,000
张三: 好，那就这么定了。
"""

VTT = """WEBVTT

00:00:01.000 --> 00:00:03.000
<v 王五>这个方案我同意。</v>

00:00:03.500 --> 00:00:06.000
<v 赵六>那我明天把文档补上。</v>
"""


def test_parse_srt(tmp_path):
    path = tmp_path / "sample.srt"
    path.write_text(SRT, encoding="utf-8")
    segments = parsing.load(str(path))
    assert len(segments) == 3
    assert segments[0].speaker == "张三"
    assert segments[1].start == 4.5
    assert segments[0].stamp == "00:01"


def test_parse_vtt_speaker_tags(tmp_path):
    path = tmp_path / "sample.vtt"
    path.write_text(VTT, encoding="utf-8")
    segments = parsing.load(str(path))
    assert len(segments) == 2
    assert "我同意" in segments[0].text


def test_parse_plain_with_speakers(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("张三: 我们决定用方案 B。\n李四: 我来补测试。\n", encoding="utf-8")
    segments = parsing.load(str(path))
    assert [s.speaker for s in segments] == ["张三", "李四"]


def test_speaker_stats_and_duration():
    segments = [parsing.Segment("a" * 10, "张三", 0, 10), parsing.Segment("b" * 4, "李四", 10, 25)]
    stats = parsing.speaker_stats(segments)
    assert stats[0]["speaker"] == "张三"
    assert parsing.duration(segments) == 25
