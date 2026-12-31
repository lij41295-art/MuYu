"""Local video inspection, timed text extraction and bilingual MP4 encoding."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time
from typing import Callable
import unicodedata

from . import subtitles


_HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Do not open playlists, concat scripts, image sequences or network URLs.
_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpeg,mpegts,asf,flv"
_TEXT = {"mov_text", "subrip", "ass", "ssa", "webvtt", "text", "srt", "ttml", "microdvd"}
_MAX_TRACK = 32 * 1024 * 1024


def _input(path: Path) -> list[str]:
    path = Path(path).resolve()
    if str(path).startswith(("\\\\", "//")) or not path.is_file():
        raise ValueError("请重新导入本机的视频文件。")
    return ["-protocol_whitelist", "file", "-format_whitelist", _FORMATS, "-i", str(path)]


def _read(args: list[str], timeout: int, message: str) -> bytes:
    try:
        result = subprocess.run(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, creationflags=_HIDDEN,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("视频读取超时，请检查文件或换一个较短的片段。") from None
    except OSError:
        raise RuntimeError("未能启动 FFmpeg 或 FFprobe，请检查视频工具。") from None
    if result.returncode or not result.stdout:
        raise ValueError(message)
    return result.stdout


def probe(path: Path, ffprobe: Path) -> dict:
    """Return display orientation, duration in seconds and selectable text streams."""
    fields = ("format=duration:stream=index,codec_type,codec_name,width,height,duration,"
              "sample_aspect_ratio:stream_tags=language,title:stream_side_data=rotation:"
              "stream_disposition=attached_pic")
    data = _read([str(ffprobe), "-v", "error", "-of", "json", "-show_entries", fields,
                  *_input(path)], 60, "无法读取视频，请使用 MP4、MOV、MKV 或 WebM 等视频文件。")
    try:
        meta = json.loads(data)
        streams = meta["streams"]
        video = next(s for s in streams if s["codec_type"] == "video"
                     and not s.get("disposition", {}).get("attached_pic"))
        w, h = int(video["width"]), int(video["height"])
        duration = float(video.get("duration") or meta["format"]["duration"])
        if not (w > 0 and h > 0 and math.isfinite(duration) and duration > 0):
            raise ValueError
        sar = video.get("sample_aspect_ratio", "")
        pixel_aspect = 1.0
        if re.fullmatch(r"[1-9]\d*:[1-9]\d*", sar):
            a, b = map(int, sar.split(":"))
            pixel_aspect = a / b
        rotation = next((int(s["rotation"]) for s in video.get("side_data_list", [])
                         if "rotation" in s), 0)
        if rotation % 180 == 90:
            w, h = h, w
            pixel_aspect = 1 / pixel_aspect
        tracks = []
        audio = []
        for s in streams:
            codec = s.get("codec_name", "")
            if s["codec_type"] == "audio":
                audio.append(codec)
            if s["codec_type"] == "subtitle" and codec in _TEXT:
                tags = s.get("tags", {})
                tracks.append(dict(index=int(s["index"]), language=tags.get("language", "und")[:32],
                                   title=tags.get("title", "")[:120]))
        return dict(width=w, height=h, duration=duration, tracks=tracks, aspect=w * pixel_aspect / h,
                    audio_codec=audio[0] if audio else "", audio_codecs=audio)
    except (ValueError, TypeError, KeyError, StopIteration, OverflowError, AttributeError):
        raise ValueError("没有识别到有效的视频画面或时长，请重新导入。") from None


def extract(path: Path, ffmpeg: Path, index: int) -> list[dict]:
    """Extract one absolute stream index. The caller selects it from probe()."""
    if type(index) is not int or index < 0:
        raise ValueError("请选择有效的字幕轨。")
    data = _read([str(ffmpeg), "-nostdin", "-v", "error", *_input(path),
                  "-map", f"0:{index}", "-vn", "-an", "-dn", "-fs", str(_MAX_TRACK),
                  "-f", "srt", "pipe:1"], 180, "无法提取文字字幕，请选择其他字幕轨或导入字幕文件。")
    if len(data) >= _MAX_TRACK:
        raise ValueError("内嵌字幕过大，请使用较短的片段。")
    return subtitles.parse_subtitles(data, "track.srt")


def _font(text: str) -> str:
    if re.search(r"[\u3040-\u30ff]", text):
        return "Yu Gothic"
    if re.search(r"[\u1100-\u11ff\uac00-\ud7af]", text):
        return "Malgun Gothic"
    if re.search(r"[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff]", text):
        return "Microsoft YaHei"
    if re.search(r"[\u0590-\u109f]", text):
        return "Segoe UI"
    return "Georgia"


def _width(ch: str) -> float:
    if unicodedata.combining(ch):
        return 0
    if unicodedata.east_asian_width(ch) in "WF":
        return 1.03
    if ch in " .,:;!'il|":
        return .35
    if ch in "WMwm@%&":
        return .96
    return .74 if ch.isupper() else .58


def _wrap(text: str, size: float, width: float, shrink: bool) -> tuple[list[str], float]:
    """Prefer a single line below existing captions. Split unspaced scripts, too."""
    text = " ".join(text.split())
    full = sum(map(_width, text))
    if shrink and full * size > width:
        size = max(size * .74, width / full)
    limit = width / size
    lines = []
    start = 0
    while start < len(text):
        end = split = start
        used = 0.0
        while end < len(text):
            ch = text[end]
            used += _width(ch)
            if used > limit + .001 and end > start:
                break
            end += 1
            if ch.isspace() or unicodedata.east_asian_width(ch) in "WF":
                split = end
        if end < len(text) and split > start:
            end = split
        line = text[start:end].strip()
        if line:
            lines.append(line)
        start = end
    return lines, size


def _percent(value, low: int, high: int) -> float:
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"字幕设置应在 {low}% 至 {high}% 之间。")
    return float(value)


_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: 1000
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Georgia,50,&H00DBF1FA,&H00FFFFFF,&H49190B04,&H5B0D0904,0,0,0,0,100,100,0,0,1,1,2,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass(info: dict, cues: list[dict], options: dict) -> str:
    if not isinstance(options, dict):
        raise ValueError("请检查导出选项。")
    mode = options.get("mode", "both")
    position = options.get("position", "below")
    if mode not in ("both", "burned") or position not in ("below", "above"):
        raise ValueError("请选择字幕类型和译文位置。")
    burned = mode == "burned"
    default_bottom = (3 if position == "below" else 18) if burned else 5
    bottom = 10 * _percent(options.get("bottom", default_bottom), 1, 40)
    size = 10 * _percent(options.get("size", 5.1), 2, 8)
    aspect = info.get("aspect", info["width"] / info["height"])
    if not .1 <= aspect <= 16:
        raise ValueError("此视频的宽高比超出字幕排版范围。")
    width = round(1000 * aspect)
    events = [_HEADER.format(width=width)]
    translated = False
    for i, q in enumerate(cues, 1):
        start, end = q["start"], q["end"]
        if start < 0 or end <= start:
            raise ValueError(f"第 {i} 条字幕时间无效，请修复时间轴。")
        if start >= info["duration"] * 1000:
            continue
        start = (start + 5) // 10
        end = max(start + 1, (end + 5) // 10)
        interval = f'{subtitles._timestamp(start, "ass")},{subtitles._timestamp(end, "ass")}'
        slots = []
        for key in ("text", "translation"):
            if burned and key == "text":
                continue
            text = subtitles._plain(q.get(key, ""))
            if not text:
                continue
            original = key == "text"
            translated |= not original
            lines, fs = _wrap(text, size * (1.08 if original else 1), width * .90, burned)
            slots.append([(line, fs, _font(text), original) for line in lines])
        if position == "above":
            slots.reverse()
        y = 1000 - bottom
        for line, fs, face, original in reversed([part for block in slots for part in block]):
            if y < fs + 8:
                raise ValueError(f"第 {i} 条字幕过长，请先拆分，或缩小字号。")
            # All tags are generated here. Break literal control sequences before
            # passing text to libass, even for braces and hard line-break escapes.
            line = line.replace("\\", "\\\u2060").replace("{", r"\{").replace("}", r"\}")
            pos = rf"\pos({width / 2:.2f},{y - fs / 2:.2f})\fn{face}\fs{fs:.2f}"
            tint = "FFFFFF" if original else "DBF1FA"
            shadow = rf"\bord{fs*.125:.2f}\blur{fs*.19:.2f}\3a&H36&\3c&H160B02&\1c&H130802&\shad0"
            body = rf"\bord{fs*.027:.2f}\blur0.42\shad{fs*.035:.2f}\3a&H60&\1c&H{tint}&"
            for layer, effect in enumerate((shadow, body)):
                events.append(f"Dialogue: {layer},{interval},Caption,,0,0,0,,{{{pos}{effect}}}{line}\n")
            y -= 1.12 * fs
    if not translated:
        raise ValueError("视频时长内没有译文。请先翻译字幕或填写译文。")
    return "".join(events)


def _encode(command: list[str], folder: Path, duration: float,
            progress: Callable[[int], None], cancelled: Callable[[], bool]) -> None:
    log = folder / "progress.txt"
    with log.open("wb") as writer, log.open("rb") as reader:
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=writer,
                                stderr=subprocess.DEVNULL, cwd=folder, creationflags=_HIDDEN)
        try:
            last = 0
            deadline = time.monotonic() + max(1800, duration * 15)
            while proc.poll() is None:
                if cancelled():
                    raise RuntimeError("已停止导出。")
                if time.monotonic() > deadline:
                    raise RuntimeError("导出时间过长。请检查剩余空间或缩短视频。")
                for match in re.finditer(rb"out_time_us=(\d+)", reader.read()):
                    percent = min(99, int(int(match[1]) / (duration * 10000)))
                    if percent > last:
                        progress(percent)
                        last = percent
                time.sleep(.20)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        if proc.returncode:
            raise RuntimeError("视频合成失败。请检查磁盘空间及 FFmpeg 的 libass、libx264 支持。")


def preview(path: Path, ffmpeg: Path, info: dict, cue: dict, options: dict) -> bytes:
    """Use the export renderer at original resolution before reducing to a JPEG."""
    start, end = cue["start"], min(cue["end"], round(info["duration"] * 1000))
    if not 0 <= start < end:
        raise ValueError("本条字幕时间超出视频，请选择其他字幕。")
    midpoint = (start + end) / 2000
    # A frame read with input seek starts at PTS 0.
    ass = _ass(info, [dict(cue, start=0, end=2000)], options)
    with TemporaryDirectory(prefix="muyu-preview-") as folder:
        (Path(folder) / "captions.ass").write_text(ass, encoding="utf-8-sig")
        args = [str(ffmpeg), "-nostdin", "-v", "error", "-ss", f"{midpoint:.4f}",
                *_input(path), "-map", "0:V:0", "-an", "-sn", "-frames:v", "1",
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,ass=captions.ass,scale=1280:720:force_original_aspect_ratio=decrease",
                "-q:v", "2", "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1"]
        try:
            result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, cwd=folder, timeout=25,
                                    creationflags=_HIDDEN)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("未能生成预览，请检查视频工具。") from None
        if result.returncode or not result.stdout:
            raise ValueError("无法预览此帧，请换一条字幕。")
        return result.stdout


def render(path: Path, ffmpeg: Path, info: dict, cues: list[dict], options: dict,
           output: Path, progress: Callable[[int], None], cancelled: Callable[[], bool]) -> None:
    """Encode into a private directory and publish the MP4 only on success."""
    if cancelled():
        raise RuntimeError("已停止导出。")
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("导出文件已存在，请使用新文件名。")
    ass = _ass(info, cues, options)
    progress(1)
    args = [str(ffmpeg), "-nostdin", "-v", "error", "-n", "-nostats", "-progress", "pipe:1",
            *_input(path), "-map", "0:V:0", "-map", "0:a?", "-map_metadata", "-1",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,ass=captions.ass", "-c:v", "libx264",
            "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", "-fps_mode", "passthrough"]
    for i, codec in enumerate(info.get("audio_codecs", [info.get("audio_codec")])):
        if codec == "aac":
            args.extend([f"-c:a:{i}", "copy"])
        elif codec:
            args.extend([f"-c:a:{i}", "aac", f"-b:a:{i}", "256k"])
    args.extend(["-movflags", "+faststart", "render.mp4"])
    try:
        with TemporaryDirectory(prefix="mux-", dir=output.parent) as temp:
            folder = Path(temp)
            (folder / "captions.ass").write_text(ass, encoding="utf-8-sig")
            _encode(args, folder, info["duration"], progress, cancelled)
            if cancelled():
                raise RuntimeError("已停止导出。")
            (folder / "render.mp4").rename(output)
    except OSError:
        raise RuntimeError("无法导出 MP4。请检查 FFmpeg、磁盘空间及文件权限。") from None
    progress(100)
