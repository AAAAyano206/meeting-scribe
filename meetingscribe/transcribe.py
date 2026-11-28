"""调本地转写后端：whisper.cpp / openai-whisper / mlx-whisper，或自定义命令。"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
from typing import List, Optional

from .parsing import Segment, ScribeError, SRT_TIME, parse_timed

AUDIO_EXTS = {".m4a", ".mp3", ".wav", ".mp4", ".aac", ".flac", ".ogg", ".caf", ".aiff", ".wma"}
ENV_CMD = "MEETING_SCRIBE_TRANSCRIBE_CMD"


def audio_ext(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in AUDIO_EXTS


def available_backends() -> List[str]:
    found: List[str] = []
    if os.environ.get(ENV_CMD):
        found.append("custom")
    for name in ("whisper-cli", "whisper", "mlx_whisper"):
        if shutil.which(name):
            found.append(name)
    return found


def _run(command: List[str]) -> str:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
    except FileNotFoundError:
        raise ScribeError("找不到转写命令：%s" % command[0])
    except subprocess.TimeoutExpired:
        raise ScribeError("转写超时了（超过 1 小时）")
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip().splitlines()
        raise ScribeError("转写失败：%s" % (detail[-1] if detail else "退出码 %d" % result.returncode))
    return result.stdout


def transcribe_segments(
    path: str,
    model: str = "",
    language: str = "zh",
    backend: Optional[str] = None,
) -> str:
    if not os.path.exists(path):
        raise ScribeError("找不到音频：%s" % path)
    custom = os.environ.get(ENV_CMD)
    chosen = backend or ("custom" if custom else None)
    if chosen is None:
        backends = [name for name in ("whisper-cli", "whisper", "mlx_whisper") if shutil.which(name)]
        if not backends:
            raise ScribeError(
                "没找到本地转写工具。装一个：\n"
                "  brew install whisper-cpp   （然后 -m 指定模型）\n"
                "  pipx install openai-whisper\n"
                "  pipx install mlx-whisper     （Apple Silicon 更快）\n"
                "也可以直接给现有字幕：meeting-scribe digest 会议.srt"
            )
        chosen = backends[0]

    if chosen == "custom":
        parts = shlex.split(custom or "")
        if not parts:
            raise ScribeError("%s 是空的" % ENV_CMD)
        text = _run(parts + [path]).strip()
        return [Segment(text)] if text else []

    if chosen == "whisper-cli":
        if not model:
            raise ScribeError("whisper.cpp 需要模型：-m /path/to/ggml-base.bin")
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, "out")
            _run([chosen, "-m", model, "-f", path, "-l", language, "-osrt", "-of", base])
            produced = base + ".srt"
            if not os.path.exists(produced):
                raise ScribeError("whisper-cli 跑完了但没找到字幕文件")
            with open(produced, encoding="utf-8") as fh:
                return parse_timed(fh.read(), SRT_TIME)

    if chosen == "whisper":
        with tempfile.TemporaryDirectory() as tmp:
            _run([chosen, path, "--model", model or "base", "--language", language,
                  "--output_format", "srt", "--output_dir", tmp, "--fp16", "False"])
            base = os.path.splitext(os.path.basename(path))[0]
            produced = os.path.join(tmp, base + ".srt")
            if not os.path.exists(produced):
                raise ScribeError("whisper 跑完了但没找到输出文件")
            with open(produced, encoding="utf-8") as fh:
                return parse_timed(fh.read(), SRT_TIME)

    if chosen == "mlx_whisper":
        with tempfile.TemporaryDirectory() as tmp:
            _run([shutil.which("python") or "python", "-m", "mlx_whisper", path,
                  "--model", model or "mlx-community/whisper-base-mlx",
                  "--language", language, "--output-dir", tmp, "--output-format", "srt"])
            files = [name for name in os.listdir(tmp) if name.endswith(".srt")]
            if not files:
                raise ScribeError("mlx_whisper 跑完了但没找到输出文件")
            with open(os.path.join(tmp, files[0]), encoding="utf-8") as fh:
                return parse_timed(fh.read(), SRT_TIME)

    raise ScribeError("不认识的转写后端：%s" % chosen)


def transcribe(path: str, model: str = "", language: str = "zh", backend: Optional[str] = None) -> str:
    """兼容旧接口：只返回纯文本。"""
    segments = transcribe_segments(path, model=model, language=language, backend=backend)
    return "\n".join(segment.text for segment in segments).strip()
