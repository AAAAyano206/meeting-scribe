# meeting-scribe 📝


[![test](https://github.com/AAAAyano206/meeting-scribe/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/meeting-scribe/actions/workflows/test.yml)
[![release](https://github.com/AAAAyano206/meeting-scribe/actions/workflows/release.yml/badge.svg)](https://github.com/AAAAyano206/meeting-scribe/actions/workflows/release.yml)
把会议录音变成一份能直接发出去的纪要：**本地转写 → 摘要 → 待办 / 决定 / 待确认问题**。全程不联网，音频不出本机。

```
$ meeting-scribe digest ~/Meetings/standup.m4a -o minutes.md --title "v0.2 发布站会"
纪要写好了：minutes.md
  8 段 · 4 条待办 · 2 个决定
```

生成的 Markdown：

```markdown
# v0.2 发布站会

- 日期：2026-11-28
- 片段：8 段 · 时长约 44 秒
- 说话人：张三、李四、王五

## 摘要
- 今天主要对一下 v0.2 的发布节奏，顺便看下灰度名单。
- 我这边的测试还差两组边界用例，我来负责补齐，周三前给结果。
- 灰度名单需要运营确认，我今晚找他们对一下。

## 待办
- [ ] 我这边的测试还差两组边界用例，我来负责补齐，周三前给结果。（李四）
- [ ] 灰度名单需要运营确认，我今晚找他们对一下。（王五）
- [ ] TODO: 把发布 checklist 补上回滚步骤 @王五。（@王五）

## 决定
- 那就这么定了，下周四发，先 10% 灰度。

## 待确认
- 王五: 监控告警这块谁来接？现在告警是发到群里的。

## 全文
`00:02` **张三** 今天主要对一下 v0.2 的发布节奏…
```

## 转写用哪个后端

不内置模型（模型动辄几百 MB），而是调用你本机已有的工具；都没有时也可以直接把现成字幕喂进来。

| 后端 | 安装 | 说明 |
| --- | --- | --- |
| `whisper-cli` | `brew install whisper-cpp` | 需要 `-m` 指定 ggml 模型路径，最快 |
| `whisper` | `pipx install openai-whisper` | `--model base/small/medium` |
| `mlx_whisper` | `pipx install mlx-whisper` | Apple Silicon 上更快 |
| 自定义命令 | `MEETING_SCRIBE_TRANSCRIBE_CMD` | 会以 `<命令> <音频路径>` 调用，stdout 当转写结果（测试用的就是它） |
| 现成字幕 | —— | `.srt` / `.vtt` / `.txt` 直接 `digest`，不碰音频 |

优先级：`--backend` 指定 > `MEETING_SCRIBE_TRANSCRIBE_CMD` > `whisper-cli` > `whisper` > `mlx_whisper`。

```bash
# whisper.cpp（先在 Hugging Face 下个 ggml-base.bin 或更大的模型）
meeting-scribe digest 周会.m4a -m ~/models/ggml-base.bin -o 周会.md --title "周会"

# 只转写：输出后缀决定格式（.srt / .vtt / 其他=纯文本）
meeting-scribe transcribe 周会.m4a -m ~/models/ggml-base.bin -o 周会.srt

# openai-whisper
meeting-scribe transcribe 周会.m4a --model small -o 周会.txt

# 已经有字幕
meeting-scribe digest 周会.srt -o 周会.md
```

模型越大越准：`tiny` 只适合试试链路，中文会议建议 `base` 起步、正式记录用 `small` 以上。
whisper.cpp 输出的字幕带时间轴，`digest` 会沿用；如果是纯文本，全文段就不带时间戳。

## 它怎么「懂」会议

不调用大模型、不联网，做的是可解释的本地启发式：

- **摘要**：把句子按关键词权重打分（英文按词、中文按二元组，去掉「的/了/我们/然后」这类停用词），取最高的几句、按原顺序排列。
- **待办**：匹配「待办 / 下一步 / 我来 / 需要…确认 / 记得 / 跟进 / TODO / action item / I'll / we should」；`@名字` 或「让/请/由 X 来」会作为负责人；「我来」归到说话人。
- **决定**：匹配「决定 / 结论 / 拍板 / 一致同意 / 就这么定 / 确定 / 通过了 / decided / we'll go with」。
- **待确认**：带问号、「谁来」「是否」「什么时候」「多少」这类开放问题。
- **说话人**：认 `张三: …` 这种行首标签，SRT/VTT 的时间轴也会保留到全文里。

所以它像「会议速记的初稿」，比逐字稿好读，但不会替你编结论——抓不到的会在纪要里写「没抓到」。

## 用法

```bash
meeting-scribe transcribe meeting.m4a -o meeting.srt   # 本地转写
meeting-scribe digest meeting.srt                      # 摘要 + 决定 + 待办
meeting-scribe todos meeting.srt                       # 只看待办
```

## 安装

```bash
pipx install git+https://github.com/AAAAyano206/meeting-scribe
```

Python 3.9+，纯标准库（转写依赖你自己装的外部工具）。

## 命令

| 命令 | 作用 |
| --- | --- |
| `transcribe AUDIO` | 转写；`-o` 后缀 `.srt`/`.vtt` 时输出带时间轴的字幕，否则纯文本 |
| `digest SOURCE [-o FILE]` | 生成完整纪要到文件或 stdout |
| `todos SOURCE [--json]` | 只列待办（`- [ ]` 或 JSON） |
| `speakers SOURCE` | 每个人说了多少次、多少字、占比条 |
| `summarize SOURCE -n 5` | 只打印摘要 |

`SOURCE` 可以是音频，也可以是 `.srt` / `.vtt` / `.txt` / `.md`。

## 隐私

- 转写在本地跑（whisper.cpp / whisper / mlx-whisper 都是本地推理），**没有网络请求**。
- 不保存音频副本；转写结果在内存里直接变成纪要，`-o` 之外不落地。
- 生成的纪要就是你指定的那个 Markdown 文件，没有别的状态。

## 开发

```
meetingscribe/
├── transcribe.py  # 调用本地转写后端 / 自定义命令
├── parsing.py     # SRT / VTT / 纯文本 → 带时间与说话人的片段
├── extract.py     # 摘要、待办、决定、开放问题、纪要渲染
└── cli.py         # 命令行
```

```bash
uv venv && uv pip install -e ".[dev]"
pytest        # 16 个测试
```

## 发版

```bash
git push origin main
git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0
```

## License

MIT
