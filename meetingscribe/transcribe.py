"""调本地转写后端：whisper.cpp / openai-whisper / mlx-whisper，或自定义命令。"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
from typing import List, Optional

from .parsing import ScribeError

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


def transcribe(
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
        return _run(parts + [path]).strip()

    if chosen == "whisper-cli":
        if not model:
            raise ScribeError("whisper.cpp 需要模型：-m /path/to/ggml-base.bin")
        return _run([chosen, "-m", model, "-f", path, "-l", language, "-nt"]).strip()

    if chosen == "whisper":
        with tempfile.TemporaryDirectory() as tmp:
            _run([chosen, path, "--model", model or "base", "--language", language,
                  "--output_format", "txt", "--output_dir", tmp, "--fp16", "False"])
            base = os.path.splitext(os.path.basename(path))[0]
            txt = os.path.join(tmp, base + ".txt")
            if not os.path.exists(txt):
                raise ScribeError("whisper 跑完了但没找到输出文件")
            with open(txt, encoding="utf-8") as fh:
                return fh.read().strip()

    if chosen == "mlx_whisper":
        with tempfile.TemporaryDirectory() as tmp:
            _run([shutil.which("python") or "python", "-m", "mlx_whisper", path,
                  "--model", model or "mlx-community/whisper-base-mlx",
                  "--language", language, "--output-dir", tmp, "--output-format", "txt"])
            files = [name for name in os.listdir(tmp) if name.endswith(".txt")]
            if not files:
                raise ScribeError("mlx_whisper 跑完了但没找到输出文件")
            with open(os.path.join(tmp, files[0]), encoding="utf-8") as fh:
                return fh.read().strip()

    raise ScribeError("不认识的转写后端：%s" % chosen)
