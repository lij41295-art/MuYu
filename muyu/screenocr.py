"""Read burned-in Chinese captions with FFmpeg and Windows Media OCR, offline."""
from __future__ import annotations

from collections import Counter
from contextlib import closing, contextmanager, ExitStack
import ctypes as ct
from difflib import SequenceMatcher
from itertools import chain, pairwise
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from threading import Event, Thread
from typing import Callable
from uuid import UUID


_FPS = 3
_PTR, _INT = ct.c_void_p, ct.c_int32
_ASYNC_INFO = "00000036-0000-0000-c000-000000000046"
_BYTE_ACCESS = "905a0fef-bc53-11df-8c49-001e4fc686da"
_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,mpeg,mpegts,flv,asf,ogg"
_CJK = r"\u3400-\u9fff\uf900-\ufaff\u3000-\u303f\uff01-\uff65"
_GAPS = re.compile(rf"(?<=[{_CJK}])\s+|\s+(?=[{_CJK}])")


def available() -> bool:
    """The installed language component is checked at scan time."""
    return os.name == "nt" and sys.getwindowsversion().major >= 10


def _check(hr: int) -> None:
    if hr < 0:
        raise OSError(f"Windows OCR HRESULT 0x{hr & 0xffffffff:08X}")


def _invoke(obj, slot, *args):
    # WinRT ABI as defined by Windows.Media, Windows.Graphics and Windows.Storage.
    table = ct.cast(obj, ct.POINTER(ct.POINTER(_PTR))).contents
    method = ct.WINFUNCTYPE(_INT, _PTR, *map(type, args))(table[slot])
    _check(method(obj, *args))


def _get(obj, slot, *args, as_type=_PTR):
    result = as_type()
    _invoke(obj, slot, *args, ct.pointer(result))
    return result


def _query(obj, iid):
    return _get(obj, 0, ct.c_char_p(UUID(iid).bytes_le))


def _release(ptr):
    # IUnknown::Release returns an unsigned reference count, not an HRESULT.
    table = ct.cast(ptr, ct.POINTER(ct.POINTER(_PTR))).contents
    ct.WINFUNCTYPE(ct.c_uint32, _PTR)(table[2])(ptr)


def _owned(stack, ptr):
    if not ptr:
        raise RuntimeError("请在 Windows 的中文语言选项中安装光学字符识别功能，或导入字幕文件。")
    stack.callback(_release, ptr)
    return ptr


@contextmanager
def _recognizer(cancelled):
    """Construct WinRT objects on the worker and release in reverse order."""
    rt = ct.WinDLL("combase.dll")
    rt.WindowsGetStringRawBuffer.restype = _PTR
    with ExitStack() as stack:
        _check(rt.RoInitialize(1))  # RO_INIT_MULTITHREADED
        stack.callback(rt.RoUninitialize)

        def factory(name, iid):
            text, obj = _PTR(), _PTR()
            _check(rt.WindowsCreateString(name, len(name), ct.byref(text)))
            try:
                _check(rt.RoGetActivationFactory(text, UUID(iid).bytes_le, ct.byref(obj)))
                return _owned(stack, obj)
            finally:
                rt.WindowsDeleteString(text)

        ocr = factory("Windows.Media.Ocr.OcrEngine", "5bffa85a-3384-3540-9940-699120d428a8")
        bitmap = factory("Windows.Graphics.Imaging.SoftwareBitmap", "df0385db-672f-4a9d-806e-c2442f343e86")
        buffer = factory("Windows.Storage.Streams.Buffer", "71af914d-c10f-484b-bc50-14bc623b3a27")
        languages = factory("Windows.Globalization.Language", "9b0252ac-0c27-44f8-b792-9793fb66c63e")
        tag = _PTR()
        _check(rt.WindowsCreateString("zh-Hans-CN", 10, ct.byref(tag)))
        try:
            language = _owned(stack, _get(languages, 6, tag))
        finally:
            rt.WindowsDeleteString(tag)
        engine = _owned(stack, _get(ocr, 9, language))  # TryCreateFromLanguage

        def recognize(pixels: bytes, width: int, height: int) -> str:
            if len(pixels) != width * height:
                raise RuntimeError("视频帧不完整，请检查视频。")
            with ExitStack() as frame:
                buf = _owned(frame, _get(buffer, 6, _INT(len(pixels))))
                _invoke(buf, 8, _INT(len(pixels)))  # IBuffer.Length
                access = _owned(frame, _query(buf, _BYTE_ACCESS))
                dst = _get(access, 3)
                if not dst:
                    raise RuntimeError("无法准备 OCR 图像。")
                ct.memmove(dst, pixels, len(pixels))
                # SoftwareBitmap.CreateCopyFromBuffer with BitmapPixelFormat.Gray8
                image = _owned(frame, _get(bitmap, 9, buf, _INT(62), _INT(width), _INT(height)))
                op = _owned(frame, _get(engine, 6, image))  # RecognizeAsync
                state = _owned(frame, _query(op, _ASYNC_INFO))
                deadline = time.monotonic() + 15
                while _get(state, 7, as_type=_INT).value == 0:
                    if cancelled() or time.monotonic() > deadline:
                        _invoke(state, 9)  # IAsyncInfo.Cancel
                        raise RuntimeError("已停止识别。" if cancelled() else "OCR 超时，请缩小字幕区域。")
                    time.sleep(.003)
                result = _owned(frame, _get(op, 8))  # GetResults
                handle = _get(result, 8)  # OcrResult.Text
                if not handle:
                    return ""
                try:
                    count = _INT()
                    addr = rt.WindowsGetStringRawBuffer(handle, ct.byref(count))
                    return ct.wstring_at(addr, count.value) if addr else ""
                finally:
                    rt.WindowsDeleteString(handle)
        yield recognize


def _clean(text: str) -> str:
    text = _GAPS.sub("", " ".join(text.split())).strip()
    return text if len(text) <= 180 and re.search(r"[\u3400-\u9fff]", text) else ""


def _key(text: str) -> str:
    return "".join(c for c in text if c.isalnum()).lower()


def _similar(left: str, right: str) -> bool:
    if left == right:
        return True
    if min(len(left), len(right)) < 2 or max(len(left), len(right)) > min(len(left), len(right)) * 2:
        return False
    return SequenceMatcher(None, left, right, autojunk=False).ratio() >= .66


def _votes(guesses):
    # The two views of a frame are correlated. Count each reading at most once.
    words = list(dict.fromkeys(filter(None, map(_clean, guesses))))
    return list(dict.fromkeys(map(_key, words))), words


def _winner(counts):
    return max(counts, key=lambda s: (counts[s], len(s)))


def _changed(counts, keys, following, matches):
    # A one-character change can be a real cut. Require a stable caption
    # followed by two frames that agree on its replacement.
    leader = _winner(counts)
    if counts[leader] < 2 or leader in keys or leader in following:
        return False
    for key in keys:
        if key not in following:
            continue
        # A second, truncated view may be identical across both captions.
        if not matches or (len(key) == len(leader) and counts[key] < 2):
            return True
    return False


def _group(readings, duration: int) -> list[dict]:
    """Vote across frames, bridge single missing samples and discard flashes."""
    events = []
    frames = chain(map(_votes, readings), [([], [])])
    for tick, ((keys, words), (following, _)) in enumerate(pairwise(frames)):
        if not words:
            continue
        if events and tick - events[-1][1] <= 2:
            event = events[-1]
            common = [key for key, _ in event[2].most_common(3)]
            matches = any(k in common for k in keys)
            change = _changed(event[2], keys, following, matches)
            if not change and (matches or any(_similar(k, old) for k in keys for old in common)):
                event[1] = tick
                event[2].update(keys)
                event[3].update(words)
                continue
            if not change and tick == event[1] + 1 and any(k in following for k in common):
                continue  # Ignore a single garbled frame between matching samples.
        events.append([tick, tick, Counter(keys), Counter(words)])
    cues = []
    for first, last, counts, texts in events:
        if first == last or counts.most_common(1)[0][1] < 2:
            continue
        key = _winner(counts)
        text = max((s for s in texts if _key(s) == key), key=lambda s: (texts[s], len(s)))
        start = max(0, round(first * 1000 / _FPS - 90))
        end = min(duration, round((last + 1) * 1000 / _FPS + 90))
        if cues:
            previous = cues[-1]
            if _key(previous["text"]) == key and start - previous["end"] < 750:
                previous["end"] = end
                continue
            if start < previous["end"]:
                start = previous["end"] = round((start + previous["end"]) / 2)
        if end > start:
            cues.append(dict(id=len(cues)+1, start=start, end=end, text=text, translation=""))
    return cues


def _samples(path, ffmpeg, width, height, top, bottom, seconds, recognize, progress, cancelled):
    # Remove local lighting so bright strokes remain legible against changing
    # backgrounds. A second, narrower view helps with widely tracked CJK glyphs.
    ratio = min(1792 / width, 1120 / height)
    w = max(64, round(width * ratio / 8) * 8)
    h = max(32, round(height * ratio * (bottom - top) / 200) * 2)
    narrow = max(48, round(w * .70 / 8) * 8)
    # Vary vertical sampling too, so both passes don't lose the same thin strokes.
    tight_h = round(h * 1.06 / 2) * 2
    filters = (
        f"fps={_FPS},crop=iw:ih*{bottom-top}/100:0:ih*{top}/100,"
        f"scale={w}:{h}:flags=lanczos,format=gray,split[orig][bg];"
        "[bg]gblur=sigma=8[blur];[orig][blur]blend=all_mode=subtract,"
        "lut=y='255-clip((val-25)*2,0,255)',split[wide][src];"
        f"[src]scale={narrow}:{tight_h},pad={w}:{tight_h}:0:0:white[tight];[wide][tight]vstack"
    )
    command = [str(ffmpeg), "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
               "-format_whitelist", _FORMATS, "-threads", "4", "-i", str(path),
               "-map", "0:V:0", "-an", "-dn", "-sn", "-filter_threads", "2",
               "-vf", filters, "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"]
    done = Event()
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        def watch():
            while not done.wait(.2):
                if cancelled() or time.monotonic() - last_read > 60:
                    if proc.poll() is None:
                        proc.kill()
                    return

        last_read = time.monotonic()
        watcher = Thread(target=watch, daemon=True)
        watcher.start()
        try:
            n = 0
            while True:
                raw = proc.stdout.read(w * (h + tight_h))
                if not raw:
                    break
                if cancelled():
                    raise RuntimeError("已停止识别。")
                last_read = time.monotonic()
                yield [recognize(raw[:w*h], w, h), recognize(raw[w*h:], w, tight_h)]
                n += 1
                progress(min(99, round(100*n/(_FPS*seconds))))
            if cancelled():
                raise RuntimeError("已停止识别。")
            if proc.wait() or not n:
                raise RuntimeError("无法读取视频画面，请检查文件和 FFmpeg。")
        finally:
            done.set()
            if proc.poll() is None:
                proc.kill()
            watcher.join()


def scan(path: Path, ffmpeg: Path, info: dict, options: dict,
         progress: Callable[[int], None], cancelled: Callable[[], bool]) -> list[dict]:
    """Scan a user-selected horizontal band in a locally staged video."""
    if not available():
        raise ValueError("画面识别需要 Windows 10 或更高版本。")
    top, bottom = options.get("top", 80), options.get("bottom", 98)
    if type(top) is not int or type(bottom) is not int or not 0 <= top < bottom <= 100 or bottom-top < 3:
        raise ValueError("请选取有效字幕范围，至少覆盖画面高度的 3%。")
    width, height, seconds = info["width"], info["height"], float(info["duration"])
    if not math.isfinite(seconds) or seconds <= 0 or min(width, height) < 32:
        raise ValueError("未能读取视频尺寸或时长。")
    if not ffmpeg or not Path(ffmpeg).is_file():
        raise ValueError("画面识别需要 FFmpeg。")
    if cancelled():
        raise RuntimeError("已停止识别。")
    progress(0)
    try:
        with _recognizer(cancelled) as recognize:
            samples = _samples(path, ffmpeg, width, height, top, bottom,
                               seconds, recognize, progress, cancelled)
            with closing(samples):
                cues = _group(samples, round(1000 * seconds))
    except OSError as exc:
        raise RuntimeError("无法调用画面识别，请检查 FFmpeg 和 Windows 中文 OCR 语言组件。") from exc
    if not cues:
        raise ValueError("未检测到稳定的中文硬字幕。请调整识别范围，或导入已有字幕文件。")
    progress(100)
    return cues
