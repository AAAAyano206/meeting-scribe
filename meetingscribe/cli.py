"""meeting-scribe 命令行。"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import tempfile
from typing import List, Optional

from . import __version__, extract, parsing, transcribe


class CliError(RuntimeError):
    """命令行可预期的错误。"""


def load_segments(source: str, model: str = "", language: str = "zh") -> List[parsing.Segment]:
    if not os.path.exists(source):
        raise CliError("找不到文件：%s" % source)
    if transcribe.audio_ext(source):
        return transcribe.transcribe_segments(source, model=model, language=language)
    return parsing.load(source)


def cmd_transcribe(args) -> int:
    segments = transcribe.transcribe_segments(
        args.audio, model=args.model, language=args.language, backend=args.backend
    )
    ext = os.path.splitext(args.output)[1].lower() if args.output else ""
    text = "\n".join(segment.text for segment in segments).strip()
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            if ext == ".srt":
                fh.write(parsing.dump_srt(segments))
            elif ext == ".vtt":
                fh.write(parsing.dump_vtt(segments))
            else:
                fh.write(text + "\n")
        print("转写写好了：%s（%d 段）" % (args.output, len(segments)))
    else:
        print(text)
    return 0


def cmd_digest(args) -> int:
    segments = load_segments(args.source, model=args.model, language=args.language)
    title = args.title or os.path.splitext(os.path.basename(args.source))[0]
    date = args.date or dt.date.today().isoformat()
    body = extract.minutes(segments, title, date=date)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(body)
        actions = extract.find_actions(segments)
        print("纪要写好了：%s" % args.output)
        print("  %d 段 · %d 条待办 · %d 个决定"
              % (len(segments), len(actions), len(extract.find_decisions(segments))))
    else:
        print(body)
    return 0


def cmd_todos(args) -> int:
    segments = load_segments(args.source, model=args.model, language=args.language)
    actions = extract.find_actions(segments)
    if args.json:
        import json as jsonlib

        print(jsonlib.dumps(actions, ensure_ascii=False, indent=2))
        return 0
    if not actions:
        print("没抓到待办。")
        return 1
    for item in actions:
        owner = item["assignee"] or "未指派"
        stamp = ("[%s] " % item["time"]) if item["time"] else ""
        print("- [ ] %s%s  —— %s" % (stamp, item["text"], owner))
    return 0


def cmd_speakers(args) -> int:
    segments = load_segments(args.source, model=args.model, language=args.language)
    stats = parsing.speaker_stats(segments)
    total = sum(item["chars"] for item in stats) or 1
    for item in stats:
        share = item["chars"] * 100.0 / total
        bar = "█" * max(1, int(share / 5))
        print("%-14s %3d 次  %5d 字  %5.1f%%  %s" % (item["speaker"], item["turns"], item["chars"], share, bar))
    return 0


def cmd_summarize(args) -> int:
    segments = load_segments(args.source, model=args.model, language=args.language)
    for sentence in extract.summarize(segments, top=args.number):
        print("- " + sentence)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="meeting-scribe", description="本地会议纪要：转写、摘要、待办。")
    parser.add_argument("--version", action="version", version="meeting-scribe %s" % __version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--model", default="", help="whisper 模型（whisper.cpp 需要路径）")
    common.add_argument("--language", default="zh", help="语言，默认 zh")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("transcribe", parents=[common], help="把音频转成文字")
    p.add_argument("audio")
    p.add_argument("-o", "--output", help="写到文件")
    p.add_argument("--backend", choices=["custom", "whisper-cli", "whisper", "mlx_whisper"])
    p.set_defaults(func=cmd_transcribe)

    p = sub.add_parser("digest", parents=[common], help="生成整份纪要（Markdown）")
    p.add_argument("source", help="音频，或已有字幕/逐字稿（.srt/.vtt/.txt/.md）")
    p.add_argument("-o", "--output", default="", help="写成文件；不给就打印")
    p.add_argument("--title", default="")
    p.add_argument("--date", default="")
    p.set_defaults(func=cmd_digest)

    p = sub.add_parser("todos", parents=[common], help="只列待办（checkbox）")
    p.add_argument("source")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_todos)

    p = sub.add_parser("speakers", parents=[common], help="谁说了多少")
    p.add_argument("source")
    p.set_defaults(func=cmd_speakers)

    p = sub.add_parser("summarize", parents=[common], help="只打印摘要")
    p.add_argument("source")
    p.add_argument("-n", "--number", type=int, default=5)
    p.set_defaults(func=cmd_summarize)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    try:
        return int(args.func(args) or 0)
    except (CliError, parsing.ScribeError) as exc:
        print("出错：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
