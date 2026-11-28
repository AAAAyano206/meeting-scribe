# Changelog

## v0.1.1 — 2026-11-28

真机验证时修的两处：

- `transcribe -o x.srt` 现在写的是真正带时间轴的字幕（之前直接写纯文本，`digest` 读不了）
- SRT/VTT 的结束时间现在会正确解析（之前只保留开始时间，纪要里的「时长」不准）

## v0.1.0 — 2026-11-28

第一个版本。

- `transcribe`：调用本地 whisper.cpp / openai-whisper / mlx-whisper，也支持自定义命令与现成字幕
- `digest`：生成 Markdown 纪要（摘要、待办、决定、待确认、带时间轴的全文）
- `todos`：只列待办，`@名字`「让 X 来」「我来」都能认负责人，支持 `--json`
- `speakers`：每个说话人的发言次数/字数/占比
- `summarize`：关键词加权的抽取式摘要，纯本地启发式
- 解析 SRT / VTT / 纯文本，保留时间戳与说话人
- 全程本地，不联网、不留音频副本
