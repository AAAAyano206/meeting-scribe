import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meetingscribe import extract, parsing


def segments():
    return [
        parsing.Segment("今天主要聊发布节奏和测试覆盖。", "张三", 1, 4),
        parsing.Segment("我来负责补测试，周三前给结果。", "李四", 4, 8),
        parsing.Segment("需要确认一下灰度名单。", "张三", 8, 11),
        parsing.Segment("TODO: 找运维要一份机器清单 @王五", "李四", 11, 14),
        parsing.Segment("那就这么定了，下周发。", "张三", 14, 17),
        parsing.Segment("监控告警谁来接？", "李四", 17, 20),
        parsing.Segment("整体方案通过。", "张三", 20, 23),
    ]


def test_find_actions():
    actions = extract.find_actions(segments())
    texts = " ".join(item["text"] for item in actions)
    assert "补测试" in texts and "机器清单" in texts
    owners = {item["assignee"] for item in actions}
    assert "李四" in owners
    assert "@王五" in owners


def test_find_decisions():
    texts = " ".join(item["text"] for item in extract.find_decisions(segments()))
    assert "定了" in texts and "通过" in texts


def test_summarize_and_keywords():
    summary = extract.summarize(segments(), top=3)
    assert 1 <= len(summary) <= 3
    words = extract.keywords(segments(), 8)
    assert words


def test_minutes_sections():
    body = extract.minutes(segments(), "周会", date="2026-11-28")
    for heading in ("# 周会", "## 摘要", "## 待办", "## 决定", "## 待确认", "## 全文"):
        assert heading in body
    assert "- [ ]" in body
    assert "日期：2026-11-28" in body
