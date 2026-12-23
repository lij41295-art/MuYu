"""Plain-text subtitle interchange, timing checks and non-destructive repair.

Cues use signed integer milliseconds and half-open intervals [start, end).
Imported styles, positioning and speaker annotations are not retained.
"""
from __future__ import annotations

import codecs
import html
import re
import unicodedata
from typing import Iterable


_CLOCK = re.compile(r"(-)?(?:(\d{1,8}):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,6}))?")
_ARROW = re.compile(r"(-?\d+:[\d:.,]+)\s*-->\s*(-?\d+:[\d:.,]+)(?:\s+.*)?")
_TAG = re.compile(
    r"</?(?:i|b|u|s|font|c|v|lang|ruby|rt)(?:[ .\t][^<>\n]*)?>"
    r"|<(?:\d+:)?\d{2}:\d{2}\.\d{1,6}>", re.I,
)
_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_ASS_TOKEN = re.compile(r"\\[Nnh{}\u2060]|\{\\[^{}\n]*\}")
_ASS_FIELDS = "Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"
_ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Microsoft YaHei,54,&H00FFFFFF,&H000000FF,&H00141414,&H78000000,0,0,0,0,100,100,0,0,1,3,1,2,60,60,55,1

[Events]
Format: """ + _ASS_FIELDS + "\n"


def _decode(data: bytes) -> str:
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("请提供字幕文件的原始字节。")
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        encodings = ("utf-32",)
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encodings = ("utf-16",)
    elif data.startswith(codecs.BOM_UTF8):
        encodings = ("utf-8-sig",)
    elif b"\x00" in data[:1024]:
        sample = data[:1024]
        encodings = ("utf-16-le",) if sample[1::2].count(0) > sample[::2].count(0) else ("utf-16-be",)
    else:
        encodings = ("utf-8", "gb18030", "big5", "cp1252")
    for encoding in encodings:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\0" not in text:
            return text.replace("\r\n", "\n").replace("\r", "\n")
    raise ValueError("无法识别字幕编码，请将文件另存为 UTF-8 后重试。")


def _milliseconds(token: str, line_no: int) -> int:
    match = _CLOCK.fullmatch(token.strip())
    if match:
        sign, hours, mins, secs, fraction = match.groups()
        if int(mins) < 60 and int(secs) < 60:
            seconds = int(hours or "0") * 3600 + int(mins) * 60 + int(secs)
            return (-1 if sign else 1) * (seconds * 1000 + int(((fraction or "") + "000")[:3]))
    raise ValueError(f"第 {line_no} 行的时间格式不正确，请检查时、分、秒和小数位。")


def _plain(text: str) -> str:
    text = _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    # Blank lines have structural meaning in SRT and WebVTT.
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def _cue(number: int, start: int, end: int, text: str) -> dict:
    return {"id": number, "start": start, "end": end, "text": _plain(text), "translation": ""}


def _parse_arrow(text: str, vtt: bool) -> list[dict]:
    rows = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        head = lines[i].strip()
        if not head or (vtt and re.match(r"^WEBVTT(?:[ \t]|$)", head)):
            i += 1
            continue
        if vtt and re.match(r"^(?:NOTE|STYLE|REGION)(?:[ \t]|$)", head):
            while i < len(lines) and lines[i].strip():
                i += 1
            continue
        if vtt and head.startswith(("X-TIMESTAMP-MAP=", "Kind:", "Language:")):
            i += 1
            continue
        # Numeric SRT indices and arbitrary WebVTT cue IDs are optional.
        if "-->" not in head and i + 1 < len(lines) and "-->" in lines[i + 1]:
            i += 1
        match = _ARROW.fullmatch(lines[i].strip())
        if not match:
            raise ValueError(f"第 {i + 1} 行附近缺少有效的字幕时间轴。")
        start = _milliseconds(match[1], i + 1)
        end = _milliseconds(match[2], i + 1)
        i += 1
        begin = i
        while i < len(lines) and lines[i].strip():
            if _ARROW.fullmatch(lines[i].strip()):
                break
            if lines[i].strip().isdigit() and i + 1 < len(lines) and _ARROW.fullmatch(lines[i + 1].strip()):
                break
            i += 1
        payload = "\n".join(lines[begin:i])
        payload = re.sub(r"<br\s*/?>", "\n", payload, flags=re.I)
        # Decode entities only after stripping styling, so literal &lt;b&gt; survives.
        rows.append(_cue(len(rows) + 1, start, end, html.unescape(_TAG.sub("", payload))))
    return rows


def _ass_plain(value: str) -> str:
    tokens = {r"\N": "\n", r"\n": "\n", r"\h": "\u00a0", r"\{": "{", r"\}": "}", "\\\u2060": "\\"}
    return _ASS_TOKEN.sub(lambda m: tokens.get(m[0], ""), value)


def _parse_ass(text: str) -> list[dict]:
    rows = []
    section = ""
    fields = _ASS_FIELDS.lower().split(",")
    for number, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line.lower()
            continue
        if section not in ("", "[events]"):
            continue
        key, _, body = line.partition(":")
        if key.strip().lower() == "format":
            fields = [field.strip().lower() for field in body.split(",")]
            if not {"start", "end", "text"}.issubset(fields):
                raise ValueError(f"第 {number} 行的事件格式缺少 Start、End 或 Text。")
        elif key.strip().lower() == "dialogue":
            # Text may contain any number of commas, even in custom field orders.
            pos = fields.index("text")
            parts = body.split(",", pos)
            parts = parts[:-1] + parts[-1].rsplit(",", len(fields) - pos - 1)
            if len(parts) != len(fields):
                raise ValueError(f"第 {number} 行的 ASS 对白字段不完整。")
            start = _milliseconds(parts[fields.index("start")], number)
            end = _milliseconds(parts[fields.index("end")], number)
            rows.append(_cue(len(rows) + 1, start, end, _ass_plain(parts[pos])))
    return rows


def parse_subtitles(data: bytes, filename: str) -> list[dict]:
    """Read SRT, WebVTT, ASS or SSA. Keep invalid intervals for the timing editor."""
    ext = str(filename).rsplit(".", 1)[-1].lower()
    text = _decode(data)
    if ext in {"srt", "vtt", "webvtt"}:
        rows = _parse_arrow(text, ext != "srt")
    elif ext in {"ass", "ssa"}:
        rows = _parse_ass(text)
    else:
        raise ValueError("请导入 SRT、VTT、ASS 或 SSA 字幕文件。")
    if not rows:
        raise ValueError("文件中没有可读取的字幕，请检查内容和格式。")
    return rows


def _validated(cues: Iterable[dict]) -> list[dict]:
    if not isinstance(cues, (list, tuple)):
        raise ValueError("字幕数据必须是列表。")
    for i, cue in enumerate(cues, 1):
        if not isinstance(cue, dict):
            raise ValueError(f"第 {i} 条字幕的数据格式不正确。")
        for key in ("start", "end"):
            if type(cue.get(key)) is not int:
                raise ValueError(f"第 {i} 条字幕的时间必须是整数毫秒。")
        for key in ("text", "translation"):
            if not isinstance(cue.get(key, ""), str):
                raise ValueError(f"第 {i} 条字幕的原文和译文必须是文本。")
    return list(cues)


def _timestamp(ms: int, fmt: str) -> str:
    unit = 100 if fmt == "ass" else 1000
    seconds, frac = divmod(ms, unit)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if fmt == "ass":
        return f"{hours}:{minutes:02d}:{seconds:02d}.{frac:02d}"
    sep = "," if fmt == "srt" else "."
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{frac:03d}"


def _ass_escape(text: str) -> str:
    # A zero-width word joiner prevents literal sequences such as \N in
    # a Windows path from turning into line breaks in an ASS renderer.
    text = re.sub(r"\\(?=[nNh{}\u2060])", lambda _: "\\\u2060", text)
    return text.replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")


def render_subtitles(cues, fmt: str = "srt", mode: str = "original") -> str:
    """Export original text, translations with fallback, or stacked bilingual text."""
    fmt = str(fmt).lower().lstrip(".")
    if fmt not in ("srt", "vtt", "txt", "ass"):
        raise ValueError("导出格式应为 SRT、VTT、TXT 或 ASS。")
    if mode not in ("original", "translation", "bilingual"):
        raise ValueError("请选择原文、译文或双语导出。")
    rows = _validated(cues)
    if not rows:
        raise ValueError("没有可导出的字幕。")
    blocks = []
    for i, cue in enumerate(rows, 1):
        original = _plain(cue.get("text", ""))
        translation = _plain(cue.get("translation", ""))
        text = original
        if mode == "translation":
            text = translation or original
        elif mode == "bilingual" and translation:
            text = "\n".join(filter(None, (original, translation)))
        if fmt == "txt":
            blocks.append(text)
            continue
        start, end = cue["start"], cue["end"]
        if start < 0 or end <= start:
            raise ValueError(f"第 {i} 条字幕的时间无效，请先修复时间轴。")
        if fmt == "ass":
            # ASS timestamps have centisecond resolution. Preserve a visible interval.
            start = (start + 5) // 10
            end = max(start + 1, (end + 5) // 10)
            blocks.append(f"Dialogue: 0,{_timestamp(start, fmt)},{_timestamp(end, fmt)},Default,,0,0,0,,{_ass_escape(text)}")
        else:
            times = f"{_timestamp(start, fmt)} --> {_timestamp(end, fmt)}"
            prefix = f"{i}\n" if fmt == "srt" else ""
            blocks.append(f"{prefix}{times}\n{html.escape(text, quote=False)}")
    if fmt == "ass":
        return _ASS_HEADER + "\n".join(blocks) + "\n"
    if fmt == "txt":
        return "\n".join(blocks) + "\n"
    return ("WEBVTT\n\n" if fmt == "vtt" else "") + "\n\n".join(blocks) + "\n"


def _cells(line: str) -> int:
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in line)


def lint(cues) -> list[dict]:
    """Report timing and readability issues using the original zero-based indices."""
    rows = _validated(cues)
    issues = []

    def add(index: int, code: str, message: str) -> None:
        issues.append({"index": index, "code": code, "message": message})

    for i, cue in enumerate(rows):
        start, end = cue["start"], cue["end"]
        if min(start, end) < 0:
            add(i, "negative", "时间早于零点")
        if end <= start:
            add(i, "duration", "结束时间必须晚于开始时间")
        elif end - start < 500:
            add(i, "short", "显示不足 0.5 秒，建议延长")
        elif end - start > 10_000:
            add(i, "long", "显示超过 10 秒，建议拆分")
        if i and start < rows[i - 1]["start"]:
            add(i, "order", "开始时间早于上一条，请检查排序")
        original = _plain(cue.get("text", ""))
        if not original:
            add(i, "empty", "原文为空")
        lines = original.splitlines()
        if len(lines) > 2:
            add(i, "line_count", "原文超过两行，建议拆分")
        if any(_cells(line) > 48 for line in lines):
            add(i, "line_length", "单行原文超过约 24 个汉字，建议换行")
    # Compare to the furthest end, not just the previous row, to catch nested cues.
    furthest = None
    for i in sorted(range(len(rows)), key=lambda idx: rows[idx]["start"]):
        row = rows[i]
        if row["end"] <= row["start"]:
            continue
        if furthest is not None and row["start"] < rows[furthest]["end"]:
            add(i, "overlap", f"与第 {furthest + 1} 条字幕重叠")
        if furthest is None or row["end"] > rows[furthest]["end"]:
            furthest = i
    return sorted(issues, key=lambda issue: issue["index"])


def fix_timing(cues) -> list[dict]:
    """Repair hard timing errors only, never rewriting text or dropping a cue.

    Trim the earlier cue at overlaps. If it would lose its first half second,
    move the later start instead. Use 1.5 s when no valid end time remains.
    """
    fixed = []
    for cue in sorted(_validated(cues), key=lambda row: row["start"]):
        start = max(0, cue["start"])
        if fixed and start < fixed[-1]["end"]:
            previous = fixed[-1]
            start = max(start, min(previous["end"], previous["start"] + 500))
            previous["end"] = start
        end = cue["end"] if cue["end"] > start else start + 1500
        fixed.append({**cue, "start": start, "end": end})
    return fixed
