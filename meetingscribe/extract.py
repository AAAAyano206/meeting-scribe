"""摘要、待办、决定、待确认问题——全部本地启发式，不联网。"""

from __future__ import annotations

import re
from typing import Dict, List

from .parsing import Segment

ACTION_HINT = re.compile(
    r"(待办|下一步|我来|我来负责|需要.{0,6}(做|确认|跟进|补|改|发|准备)|记得|跟进|安排|"
    r"\bTODO\b|\baction item\b|\bAI\b[:：]|\bfollow up\b|\bI'?ll\b|\bwe should\b|\bneed to\b)",
    re.IGNORECASE,
)
DECISION_HINT = re.compile(
    r"(决定|结论|拍板|一致(同意|认为)?|就这么定|定下来|确定了|通过|最终选|"
    r"\bdecided\b|\bdecision\b|\bwe'?ll go with\b|\bagreed\b|\bfinal\b)",
    re.IGNORECASE,
)
ASSIGNEE = re.compile(r"@([\w\u4e00-\u9fff]{1,16})")
CN_NAME = re.compile(r"(?:让|请|由|交给)\s*([\u4e00-\u9fff]{2,4})\s*(?:来|负责|跟进|做)")
STOPWORDS = set(
    "的 了 是 在 我 你 他 她 它 我们 你们 他们 这个 那个 就是 然后 因为 所以 但是 如果 可以 一个 没有 现在 今天 东西 事情 觉得 应该 需要 一下 还是 这样 那样 大家 其实 可能".split()
)


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text.rstrip("。，,、 ") + "。"


def _assignee(segment: Segment) -> str:
    match = ASSIGNEE.search(segment.text)
    if match:
        return "@" + match.group(1)
    match = CN_NAME.search(segment.text)
    if match:
        return match.group(1)
    if "我来" in segment.text or "i'll" in segment.text.lower():
        return segment.speaker or "我"
    return segment.speaker


def find_actions(segments: List[Segment]) -> List[Dict[str, str]]:
    actions: List[Dict[str, str]] = []
    seen = set()
    for segment in segments:
        if not ACTION_HINT.search(segment.text):
            continue
        key = segment.text.strip()
        if key in seen:
            continue
        seen.add(key)
        actions.append({
            "text": _clean(segment.text),
            "assignee": _assignee(segment),
            "speaker": segment.speaker,
            "time": segment.stamp,
        })
    return actions


def find_decisions(segments: List[Segment]) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    seen = set()
    for segment in segments:
        if not DECISION_HINT.search(segment.text):
            continue
        key = segment.text.strip()
        if key in seen:
            continue
        seen.add(key)
        items.append({"text": _clean(segment.text), "speaker": segment.speaker, "time": segment.stamp})
    return items


def find_questions(segments: List[Segment]) -> List[Dict[str, str]]:
    items = []
    for segment in segments:
        text = segment.text.strip()
        if re.search(r"[?？]|(吗|呢|怎么|为什么|是否|谁来|谁负责|哪[个些里]|什么|多少|几号|什么时候)", text):
            if len(text) >= 6:
                items.append({"text": text, "speaker": segment.speaker, "time": segment.stamp})
    return items[:12]


def _tokens(text: str) -> List[str]:
    latin = re.findall(r"[A-Za-z][A-Za-z0-9_+#.-]{2,}", text)
    cjk = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    grams: List[str] = []
    for chunk in cjk:
        for index in range(len(chunk) - 1):
            grams.append(chunk[index:index + 2])
    return [word.lower() for word in latin] + grams


def keywords(segments: List[Segment], top: int = 12) -> List[str]:
    counts: Dict[str, int] = {}
    for segment in segments:
        for token in _tokens(segment.text):
            if token in STOPWORDS:
                continue
            counts[token] = counts.get(token, 0) + 1
    ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    return [word for word, _ in ranked[:top]]


def summarize(segments: List[Segment], top: int = 5) -> List[str]:
    words = set(keywords(segments, 30))
    scored = []
    for index, segment in enumerate(segments):
        score = sum(1 for token in _tokens(segment.text) if token in words)
        length = len(segment.text)
        if length < 8:
            continue
        score += min(length, 120) / 240.0
        scored.append((score, index, segment.text.strip()))
    best = sorted(scored, key=lambda item: (-item[0], item[1]))[:top]
    chosen = sorted(best, key=lambda item: item[1])
    return [_clean(text) for _, _, text in chosen]


def minutes(segments: List[Segment], title: str, date: str = "") -> str:
    actions = find_actions(segments)
    decisions = find_decisions(segments)
    questions = find_questions(segments)
    summary = summarize(segments)
    lines: List[str] = ["# %s" % title, ""]
    if date:
        lines.append("- 日期：%s" % date)
    lines.append("- 片段：%d 段 · 时长约 %s" % (len(segments), _duration_text(segments)))
    speakers = sorted({s.speaker for s in segments if s.speaker})
    if speakers:
        lines.append("- 说话人：%s" % "、".join(speakers))
    lines.append("")
    lines.append("## 摘要")
    for sentence in summary:
        lines.append("- %s" % sentence)
    lines.append("")
    lines.append("## 待办")
    if actions:
        for item in actions:
            owner = item["assignee"] or "未指派"
            lines.append("- [ ] %s（%s）" % (item["text"], owner))
    else:
        lines.append("- 没抓到明确的待办。")
    lines.append("")
    lines.append("## 决定")
    for item in decisions:
        lines.append("- %s" % item["text"])
    if not decisions:
        lines.append("- 没抓到明确的决定。")
    lines.append("")
    lines.append("## 待确认")
    for item in questions:
        lines.append("- %s%s" % (("%s: " % item["speaker"]) if item["speaker"] else "", item["text"]))
    if not questions:
        lines.append("- 没有明显的开放问题。")
    lines.append("")
    lines.append("## 全文")
    for segment in segments:
        prefix = ("**%s** " % segment.speaker) if segment.speaker else ""
        stamp = ("`%s` " % segment.stamp) if segment.stamp else ""
        lines.append("%s%s%s" % (stamp, prefix, segment.text))
    lines.append("")
    return "\n".join(lines)


def _duration_text(segments: List[Segment]) -> str:
    total = int(max((s.end for s in segments), default=0))
    if total <= 0:
        return "未知"
    return "%d 分 %d 秒" % (total // 60, total % 60) if total >= 60 else "%d 秒" % total
