"""Local media selection, temporary uploads, preview streams and finished exports."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
from threading import Lock
import time
from urllib.parse import quote

from . import video, subtitles

TYPES = {"mp4": "video/mp4", "m4v": "video/mp4", "mov": "video/quicktime",
         "webm": "video/webm", "mkv": "video/x-matroska", "avi": "video/x-msvideo",
         "mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "aac": "audio/aac",
         "opus": "audio/ogg", "ogg": "audio/ogg", "flac": "audio/flac", "wma": "audio/x-ms-wma"}
MB = 1024 * 1024
PICKING = Lock()


def pick():
    """Native dialog can associate a local video with its sibling SRT without sharing a directory."""
    if os.name != "nt":
        raise ValueError("请拖入视频，或同时选择视频与字幕。")
    import ctypes as c
    from ctypes import wintypes as w

    class FileInfo(c.Structure):
        _fields_ = [
            ("structSize", w.DWORD), ("owner", w.HWND), ("instance", w.HINSTANCE),
            ("filters", w.LPCWSTR), ("custom", w.LPWSTR), ("customMax", w.DWORD),
            ("filterIndex", w.DWORD), ("filename", w.LPWSTR), ("maxfile", w.DWORD),
            ("filetitle", w.LPWSTR), ("maxtitle", w.DWORD), ("initial", w.LPCWSTR),
            ("title", w.LPCWSTR), ("flags", w.DWORD), ("offset", w.WORD), ("extension", w.WORD),
            ("defaultExt", w.LPCWSTR), ("data", c.c_void_p), ("hook", c.c_void_p),
            ("template", w.LPCWSTR), ("reserved", c.c_void_p), ("reservedSize", w.DWORD),
            ("flagsEx", w.DWORD)]
    if not PICKING.acquire(blocking=False):
        raise ValueError("请先完成已打开的文件选择窗口。")
    try:
        dialog = c.WinDLL("comdlg32")
        buf = c.create_unicode_buffer(32768)
        opts = FileInfo()
        opts.structSize = c.sizeof(opts)
        opts.filename = c.cast(buf, w.LPWSTR)
        opts.maxfile = len(buf)
        opts.title = "幕语 · 选择音视频（同时查找同名字幕）"
        opts.filters = "视频与音频\0" + ";".join("*." + k for k in TYPES) + "\0\0"
        opts.filterIndex = 1
        opts.flags = 0x00000008 | 0x00001000 | 0x00000800 | 0x00080000 | 0x02000000 | 0x00000004
        if not dialog.GetOpenFileNameW(c.byref(opts)):
            if dialog.CommDlgExtendedError():
                raise ValueError("无法打开选择窗口，可把视频拖入工作台。")
            return None
        return Path(buf.value)
    finally:
        PICKING.release()


@dataclass
class Clip:
    path: Path
    info: dict
    sidecars: list[Path]
    temp: TemporaryDirectory | None
    last: float

    def read_sidecar(self, index: int):
        if type(index) is not int or not 0 <= index < len(self.sidecars):
            raise ValueError("未找到对应的字幕文件。")
        sub = self.sidecars[index]
        if sub.is_symlink() or not sub.is_file() or sub.stat().st_size > 32*MB:
            raise ValueError("同名字幕无法打开，请手动导入。")
        return subtitles.parse_subtitles(sub.read_bytes(), sub.name)


class Storage:
    """Only the picker and startup CLI can supply local paths. The browser uses opaque IDs."""

    def __init__(self, probe):
        self.probe = probe
        self.files = {}
        self.lock = Lock()
        self.initial = None

    def add(self, path: Path, temp=None):
        path = path.resolve()
        ext = path.suffix.lower().lstrip(".")
        if ext not in TYPES or not path.is_file():
            raise ValueError("请选择支持的音频或视频。")
        is_video = TYPES[ext].startswith("video")
        info = {"tracks": [], "width": 0, "height": 0, "duration": 0}
        if is_video and self.probe:
            info.update(video.probe(path, self.probe))
        candidates = []
        if temp is None:
            for suffix in (".srt", ".vtt", ".ass", ".ssa", ".zh.srt", ".zh-CN.srt", ".en.srt"):
                other = path.with_suffix(suffix)
                if other.is_file() and not other.is_symlink():
                    candidates.append(other)
        clip = Clip(path, info, candidates, temp, time.monotonic())
        token = secrets.token_hex(24)
        with self.lock:
            self.files[token] = clip
        return dict(info, id=token, filename=path.name, video=is_video,
                    sidecars=[p.name for p in candidates])

    def upload(self, ext, stream, size):
        if ext not in TYPES or not 0 < size <= 2048 * MB:
            raise ValueError("请使用支持的文件格式，拖入文件最大 2 GB。")
        temp = TemporaryDirectory(prefix="muyu-media-", ignore_cleanup_errors=True)
        try:
            path = Path(temp.name) / ("source." + ext)
            with path.open("wb") as handle:
                while size:
                    data = stream.read(min(size, MB))
                    if not data:
                        raise ValueError("读取视频中断，请重新导入。")
                    handle.write(data)
                    size -= len(data)
            return self.add(path, temp)
        except Exception:
            temp.cleanup()
            raise

    def entry(self, token):
        with self.lock:
            clip = self.files.get(token) if isinstance(token, str) else None
            if not clip or not clip.path.is_file():
                raise ValueError("文件已过期或被移动，请重新导入视频。")
            clip.last = time.monotonic()
            return clip

    def get(self, token):
        clip = self.entry(token)
        if "export" in clip.info:
            raise ValueError("请选择原始视频。")
        return clip

    def finished(self, path, temp, name):
        token = secrets.token_hex(24)
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', str(name))[:100].strip() or "MuYu"
        with self.lock:
            self.files[token] = Clip(path, {"export": name + "-双语.mp4"}, [], temp, time.monotonic())
        return token

    def expire(self, force=False):
        with self.lock:
            now = time.monotonic()
            remove = [k for k, v in self.files.items() if force or now - v.last > 3600]
            for token in remove:
                # A streaming handler or active worker retains its own reference to the clip.
                del self.files[token]

    def stream(self, handler, key):
        try:
            clip = self.entry(key)
            handle = clip.path.open("rb")
        except (ValueError, OSError):
            return handler.send({"error": "文件已过期"}, status=404)
        with handle:
            size = os.fstat(handle.fileno()).st_size
            start, end = 0, size - 1
            byte_range = handler.headers.get("Range")
            if byte_range:
                match = re.fullmatch(r"bytes=(\d*)-(\d*)", byte_range)
                if not match or not any(match.groups()):
                    return handler.send(b"", status=416, extra={"Content-Range": f"bytes */{size}"})
                if not match[1]:
                    start = max(0, size-int(match[2]))
                else:
                    start = int(match[1])
                    if match[2]:
                        end = min(end, int(match[2]))
                if start > end:
                    return handler.send(b"", status=416, extra={"Content-Range": f"bytes */{size}"})
            handler.send_response(206 if byte_range else 200)
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Referrer-Policy", "no-referrer")
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
            handler.send_header("Content-Security-Policy", "default-src 'none'; media-src 'self'; sandbox")
            handler.send_header("Content-Type", TYPES[clip.path.suffix.lower()[1:]])
            handler.send_header("Accept-Ranges", "bytes")
            if byte_range:
                handler.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            if "export" in clip.info:
                handler.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(clip.info["export"]))
            left = end-start+1
            handler.send_header("Content-Length", str(left))
            handler.end_headers()
            handle.seek(start)
            try:
                while left:
                    chunk = handle.read(min(MB, left))
                    if not chunk:
                        break
                    handler.wfile.write(chunk)
                    left -= len(chunk)
            except (ConnectionError, OSError):
                pass
