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


def test_srt_end_times_are_kept():
    segments = parsing.parse_timed(SRT, parsing.SRT_TIME)
    assert segments[0].end == 4.0
    assert segments[-1].end == 12.0


def test_dump_srt_roundtrip():
    segments = parsing.parse_timed(SRT, parsing.SRT_TIME)
    again = parsing.parse_timed(parsing.dump_srt(segments), parsing.SRT_TIME)
    assert [(s.start, s.end, s.text) for s in again] == [
        (s.start, s.end, s.text) for s in segments
    ]


def test_dump_vtt_has_header_and_times():
    segments = parsing.parse_timed(SRT, parsing.SRT_TIME)
    body = parsing.dump_vtt(segments)
    assert body.startswith("WEBVTT")
    assert "00:00:01.000 --> 00:00:04.000" in body
