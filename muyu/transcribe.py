"""Local speech recognition with FFmpeg and whisper.cpp. No network requests."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Callable
import wave


MODELS = ("ggml-base-q5_1.bin", "ggml-tiny-q5_1.bin")
VAD = "ggml-silero-v6.2.0.bin"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
Progress = Callable[[int], None]


def _stage(source: Path, target: Path) -> None:
    """Expose read-only inputs under ASCII names for Windows CLI builds."""
    if os.access(source, os.W_OK):
        try:
            os.link(source, target)
            return
        except OSError:  # Cross-volume jobs and filesystems without hard links.
            pass
    shutil.copyfile(source, target)


def _prepare(media: Path, ffmpeg: Path | None, folder: Path) -> int:
    """Produce a fixed, ASCII-named WAV in a private job directory."""
    wav = folder / "input.wav"
    if ffmpeg is None:
        _stage(media, wav)
    else:
        if not ffmpeg.is_file():
            raise ValueError("未找到 FFmpeg。请检查配置，或改用 16 kHz 单声道 WAV 文件。")
        command = [
            str(ffmpeg), "-nostdin", "-v", "error",
            "-protocol_whitelist", "file", "-i", str(media),
            "-map", "0:a:0", "-vn", "-sn", "-dn", "-ar", "16000",
            "-ac", "1", "-c:a", "pcm_s16le", "-map_metadata", "-1", "input.wav",
        ]
        result = subprocess.run(
            command, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=HIDDEN, timeout=900,
        )
        if result.returncode:
            raise ValueError("无法提取音轨。请检查文件格式、文件完整性及是否包含音频。")

    try:
        with wave.open(str(wav), "rb") as audio:
            if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (16000, 1, 2):
                raise ValueError("请使用 16 kHz 单声道 PCM 16 位 WAV 文件，或安装 FFmpeg。")
            duration = round(audio.getnframes() / 16)
    except (wave.Error, EOFError) as exc:
        raise ValueError("无法读取音频。请提供有效的 PCM WAV 文件或安装 FFmpeg。") from exc
    if duration < 100:
        raise ValueError("音频过短，无法识别。")
    return duration


def _recognize(command: list[str], folder: Path, timeout: float, update: Progress) -> None:
    """Monitor native progress without pipe deadlocks or transcript logging."""
    log_path = folder / "progress.log"
    deadline = time.monotonic() + timeout
    percent = 10
    with log_path.open("wb") as log, log_path.open("rb") as reader:
        proc = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=log, cwd=folder, creationflags=HIDDEN,
        )
        try:
            while proc.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("离线转录超时。请分成较短片段后重试。")
                try:
                    proc.wait(timeout=0.35)
                except subprocess.TimeoutExpired:
                    pass
                for match in re.finditer(rb"progress\s*=\s*(\d+)%", reader.read()):
                    value = min(98, 10 + int(match[1]) * 88 // 100)
                    if value > percent:
                        percent = value
                        update(percent)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        if proc.returncode in (0xC0000135, 0xC000007B):
            raise RuntimeError("缺少运行库。请确认已安装 Microsoft Visual C++ v14 x64 运行库，并检查 DLL。")
        if proc.returncode or not (folder / "result.json").is_file():
            raise RuntimeError("转录失败。请确认语言、模型及 whisper.cpp 运行文件完整，或尝试更短的音频。")


def _read_results(path: Path, duration: int) -> list[dict]:
    cues = []
    try:
        segments = json.loads(path.read_text(encoding="utf-8-sig"))["transcription"]
        for segment in segments:
            text = segment["text"].strip()
            offsets = segment["offsets"]
            start = max(int(offsets["from"]), cues[-1]["end"] if cues else 0)
            end = min(int(offsets["to"]), duration)
            if not text or start >= end:
                continue
            cues.append(dict(id=len(cues) + 1, start=start, end=end, text=text, translation=""))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise RuntimeError("无法读取识别结果，请确认 whisper.cpp 版本和模型文件完整。") from exc
    if not cues:
        raise ValueError("没有检测到清晰的人声。请检查音轨，或尝试手动选择语音语言。")
    return cues


def transcribe(media: Path, ffmpeg: Path | None, whisper_dir: Path,
               language: str = "auto", progress: Progress | None = None) -> list[dict]:
    """Return subtitle cues in milliseconds. Use ffmpeg=None for predecoded WAV."""
    update = progress if progress is not None else lambda _: None
    source, tools = Path(media).resolve(), Path(whisper_dir).resolve()
    cli = tools / ("whisper-cli.exe" if os.name == "nt" else "whisper-cli")
    model = next((tools / name for name in MODELS if (tools / name).is_file()), None)
    if not source.is_file():
        raise ValueError("没有找到要转录的文件。")
    if not cli.is_file() or model is None:
        raise ValueError("缺少 whisper-cli 或多语言模型，请参阅 docs/whisper.md。")
    if not isinstance(language, str) or not re.fullmatch(r"auto|[a-z]{2,3}", language):
        raise ValueError("语音语言应为 auto 或小写语言代码，例如 zh、en、ja。")

    update(1)
    try:
        with tempfile.TemporaryDirectory(prefix="muyu-asr-") as directory:
            folder = Path(directory)
            duration = _prepare(source, Path(ffmpeg).resolve() if ffmpeg else None, folder)
            update(10)
            workers = max(1, min(4, (os.cpu_count() or 2) - 1))
            # The native CLI can misinterpret model paths containing CJK
            # characters. Keep the executable in place and pass relative names.
            _stage(model, folder / model.name)
            command = [
                str(cli), "-m", model.name, "-l", language, "-t", str(workers),
                "-ng", "-pp", "-ml", "60", "-oj", "-of", "result", "-f", "input.wav",
            ]
            if (tools / VAD).is_file():
                _stage(tools / VAD, folder / VAD)
                command.extend(["--vad", "-vm", VAD, "-vsd", "500"])
            _recognize(command, folder, max(300, duration / 500), update)
            result = _read_results(folder / "result.json", duration)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("提取音轨超时，请分段处理。") from exc
    except TimeoutError as exc:
        raise RuntimeError(str(exc)) from exc
    except OSError as exc:
        raise RuntimeError("无法运行本地转录工具。请检查文件权限、剩余空间和运行库。") from exc
    update(100)
    return result
