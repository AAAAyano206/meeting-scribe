"""读取字幕/纯文本：SRT、VTT、带说话人的逐字稿都认。"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import List, Optional


class ScribeError(RuntimeError):
    """可以预期的错误。"""


@dataclass
class Segment:
    text: str
    speaker: str = ""
    start: float = 0.0
    end: float = 0.0

    @property
    def stamp(self) -> str:
        if self.start <= 0:
            return ""
        total = int(self.start)
        hours, rest = divmod(total, 3600)
        minutes, seconds = divmod(rest, 60)
        if hours:
            return "%02d:%02d:%02d" % (hours, minutes, seconds)
        return "%02d:%02d" % (minutes, seconds)


SRT_TIME = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")
VTT_TIME = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})\.(\d{3})")
SPEAKER = re.compile(r"^\s*(?:\[(\d[\d:]*)\]\s*)?([^:：]{1,24})[:：]\s*(.+)$")
TAG = re.compile(r"<[^>]+>")


def _stamp(match: re.Match, offset: int = 0) -> float:
    hours = match.group(1 + offset)
    minutes = match.group(2 + offset)
    seconds = match.group(3 + offset)
    millis = match.group(4 + offset)
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000.0


def parse_timed(text: str, pattern: re.Pattern) -> List[Segment]:
    lines = text.splitlines()
    segments: List[Segment] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        match = pattern.search(line)
        if not match:
            index += 1
            continue
        start = _stamp(match)
        if match.re.groups >= 8:
            end = _stamp(match, 4)
        else:
            end_match = pattern.search(line, match.end())
            end = _stamp(end_match) if end_match else start
        index += 1
        body: List[str] = []
        while index < len(lines) and not pattern.search(lines[index]) and lines[index].strip():
            if lines[index].strip().isdigit():
                index += 1
                continue
            body.append(TAG.sub("", lines[index]).strip())
            index += 1
        speaker, content = split_speaker(" ".join(body).strip())
        if content:
            segments.append(Segment(content, speaker, start, end))
    return segments


def split_speaker(text: str):
    match = SPEAKER.match(text)
    if not match:
        return "", text
    name = match.group(2).strip()
    if len(name) > 24 or name.lower() in ("http", "https"):
        return "", text
    return name, match.group(3).strip()


def parse_plain(text: str) -> List[Segment]:
    segments: List[Segment] = []
    for raw in text.splitlines():
        line = TAG.sub("", raw).strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("WEBVTT") or line.startswith("NOTE"):
            continue
        if line.replace("-", "").replace(":", "").replace(".", "").strip() == "":
            continue
        speaker, content = split_speaker(line)
        if content:
            segments.append(Segment(content, speaker))
    return segments


def load(path: str) -> List[Segment]:
    if not os.path.exists(path):
        raise ScribeError("找不到文件：%s" % path)
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".srt":
        segments = parse_timed(text, SRT_TIME)
    elif ext in (".vtt", ".webvtt"):
        segments = parse_timed(text, VTT_TIME)
    else:
        segments = parse_timed(text, SRT_TIME) or parse_timed(text, VTT_TIME) or parse_plain(text)
    if not segments:
        raise ScribeError("这个文件里没读到内容：%s" % path)
    return segments


def speaker_stats(segments: List[Segment]) -> List[dict]:
    stats: dict = {}
    for segment in segments:
        key = segment.speaker or "（未标注）"
        item = stats.setdefault(key, {"speaker": key, "turns": 0, "chars": 0})
        item["turns"] += 1
        item["chars"] += len(segment.text)
    return sorted(stats.values(), key=lambda item: (-item["chars"], item["speaker"]))


def full_text(segments: List[Segment]) -> str:
    return "\n".join(
        ("%s%s" % ("%s: " % s.speaker if s.speaker else "", s.text)) for s in segments
    )


def duration(segments: List[Segment]) -> float:
    return max((s.end for s in segments), default=0.0)

def fmt_srt_time(seconds: float) -> str:
    millis = int(round(max(0.0, seconds) * 1000))
    hours, rest = divmod(millis, 3600000)
    minutes, rest = divmod(rest, 60000)
    secs, ms = divmod(rest, 1000)
    return "%02d:%02d:%02d,%03d" % (hours, minutes, secs, ms)


def dump_srt(segments: List[Segment]) -> str:
    blocks: List[str] = []
    for index, segment in enumerate(segments, start=1):
        end = segment.end if segment.end > segment.start else segment.start + 3.0
        speaker = segment.speaker + ": " if segment.speaker else ""
        blocks.append(
            "%d\n%s --> %s\n%s%s" % (index, fmt_srt_time(segment.start), fmt_srt_time(end), speaker, segment.text)
        )
    return "\n\n".join(blocks) + "\n"


def dump_vtt(segments: List[Segment]) -> str:
    blocks: List[str] = ["WEBVTT", ""]
    for segment in segments:
        end = segment.end if segment.end > segment.start else segment.start + 3.0
        start_s = fmt_srt_time(segment.start).replace(",", ".")
        end_s = fmt_srt_time(end).replace(",", ".")
        speaker = segment.speaker + ": " if segment.speaker else ""
        blocks.append("%s --> %s\n%s%s" % (start_s, end_s, speaker, segment.text))
        blocks.append("")
    return "\n".join(blocks)
