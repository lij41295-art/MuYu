"""MuYu • Start the local, single-user subtitle workspace."""
import argparse
import base64
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from muyu import __version__, language, online, subtitles, transcribe, media, video, screenocr

ROOT = Path(__file__).resolve().parent
HOME = Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT
WHISPER = Path(os.getenv("MUYU_WHISPER_DIR") or HOME / "tools" / "whisper").resolve()
WORKERS = Lock()
TASKS = {}
CANCEL = {}
NONCE = secrets.token_urlsafe(32)
MB = 1024 * 1024
MEDIA = {"wav", "mp3", "m4a", "mp4", "m4v", "mov", "mkv", "ogg", "flac", "webm", "aac", "opus", "avi", "wma"}
FORMATS = {"srt", "vtt", "ass", "txt"}
FILES = {"/": "web/index.html", "/app.js": "web/app.js", "/style.css": "web/style.css",
         "/online.js": "web/online.js",
         "/movie.js": "web/movie.js",
         "/logo.svg": "web/logo.svg", "/demo.mp4": "samples/demo.mp4",
         "/demo.json": "samples/demo.json"}
FFMPEG = shutil.which("ffmpeg")
if FFMPEG and Path(FFMPEG).resolve().parent == Path.cwd().resolve():
    # Only trust a system install, never a binary dropped in the current working folder.
    FFMPEG = shutil.which("ffmpeg", path=os.pathsep.join(
        p for p in os.get_exec_path() if p and Path(p).resolve() != Path.cwd().resolve()))
if FFMPEG:
    FFMPEG = Path(FFMPEG).resolve()
FFPROBE = shutil.which("ffprobe", path=os.pathsep.join(
    p for p in os.get_exec_path() if p and Path(p).resolve() != Path.cwd().resolve()))
if FFPROBE:
    FFPROBE = Path(FFPROBE).resolve()
local_bin = HOME / "tools" / "ffmpeg"
if (local_bin / "ffmpeg.exe").is_file() and (local_bin / "ffprobe.exe").is_file():
    FFMPEG, FFPROBE = local_bin / "ffmpeg.exe", local_bin / "ffprobe.exe"


def clean(cues):
    if not isinstance(cues, list) or len(cues) > 20000:
        raise ValueError("字幕格式不正确，或超过 20,000 条。")
    valid = []
    for i, row in enumerate(cues, 1):
        if not isinstance(row, dict):
            raise ValueError("无法读取字幕行。")
        a, b = row.get("start"), row.get("end")
        text, tr = row.get("text"), row.get("translation", "")
        if not all(type(t) is int and abs(t) < 360000000 for t in (a, b)):
            raise ValueError(f"第 {i} 条时间无效，请使用毫秒整数。")
        if not all(isinstance(x, str) and len(x) < 20000 for x in (text, tr)):
            raise ValueError(f"第 {i} 条文字格式错误或过长。")
        valid.append(dict(id=i, start=a, end=b, text=text, translation=tr))
    return valid


def extract(media):
    if not FFMPEG:
        raise ValueError("提取内嵌字幕需要 FFmpeg。")
    args = [str(FFMPEG), "-nostdin", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "file,pipe", "-i", str(media),
            "-map", "0:s:0", "-c:s", "srt", "-f", "srt", "pipe:1"]
    p = subprocess.run(args, capture_output=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if p.returncode or not p.stdout.strip():
        raise ValueError("未找到可读取的文字字幕轨。画面上的硬字幕无法提取，可改用语音识别。")
    return subtitles.parse_subtitles(p.stdout, "embedded.srt")


def launch(action, *, cancellable=False, movie=False):
    if not WORKERS.acquire(blocking=False):
        raise ValueError("上一个任务还在运行，请稍候。")
    key = secrets.token_hex(16)
    job = dict(state="working", progress=1)
    TASKS[key] = job
    stop = Event()
    if cancellable:
        CANCEL[key] = stop

    def run():
        def update(p):
            job["progress"] = max(job["progress"], min(int(p), 99))
        try:
            raw = action(update, stop.is_set) if cancellable else action(update)
            if stop.is_set():
                raise ValueError("任务已停止。")
            if movie:
                job.update(download=raw, progress=100, state="done")
                return
            result = clean(raw)
            if not result:
                raise ValueError("没有得到可用的字幕。请检查音轨及语言。")
            job.update(cues=result, progress=100, state="done")
        except (ValueError, RuntimeError) as exc:
            job.update(error=str(exc)[:400], state="error")
        except Exception:
            job.update(error="处理失败，请确认文件可读、工具齐全且格式受支持。", state="error")
        finally:
            CANCEL.pop(key, None)
            job["expires"] = time.monotonic() + 600
            WORKERS.release()

    Thread(target=run, daemon=True).start()
    return {"id": key}


class Handler(BaseHTTPRequestHandler):
    server_version = "MuYu"
    sys_version = ""

    def log_message(self, *args):
        pass

    def valid_host(self):
        return self.headers.get("Host") == self.server.host

    def send(self, data, mime="application/json; charset=utf-8", status=200, extra=None):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.valid_host() and re.fullmatch(r"/file/[0-9a-f]{48}", path):
            return self.server.clips.stream(self, path[6:])
        if not self.valid_host() or path not in FILES:
            return self.send({"error": "找不到文件"}, status=404)
        data = (ROOT / FILES[path]).read_bytes()
        if path == "/":
            data = data.replace(b"__SESSION__", NONCE.encode("ascii"))
        if path == "/demo.mp4":
            n = len(data)
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if match:
                a = int(match[1])
                b = min(int(match[2] or n-1), n-1)
                if a > b:
                    return self.send(b"", status=416)
                return self.send(data[a:b+1], "video/mp4", 206, {"Content-Range": f"bytes {a}-{b}/{n}", "Accept-Ranges": "bytes"})
        kind = {".js": "text/javascript", ".svg": "image/svg+xml", ".css": "text/css",
                ".html": "text/html", ".mp4": "video/mp4", ".json": "application/json"}
        self.send(data, kind[Path(FILES[path]).suffix])

    def do_POST(self):
        if (not self.valid_host() or self.headers.get("Origin", "http://" + self.server.host) != "http://" + self.server.host
                or self.headers.get("X-MuYu") != NONCE):
            return self.send({"error": "页面已失效，请刷新。"}, status=403)
        self.server.last_seen = time.monotonic()
        try:
            target = urlsplit(self.path)
            path = target.path
            params = parse_qs(target.query)
            size = int(self.headers.get("Content-Length", "-1"))
            if size < 0 or size > (2048 if path in ("/media", "/attach") else 32) * MB:
                raise ValueError("文件过大。媒体上限为 2 GB，字幕与项目上限为 32 MB。")
            if path == "/attach":
                ext = params.get("ext", [""])[0].lower()
                return self.send(self.server.clips.upload(ext, self.rfile, size))
            if path == "/media":
                return self.send(self.media(size, params))
            raw = self.rfile.read(size)
            if path == "/parse":
                ext = params.get("ext", ["srt"])[0]
                return self.send({"cues": clean(subtitles.parse_subtitles(raw, "input." + ext))})
            obj = json.loads(raw or b"{}")
            if not isinstance(obj, dict):
                raise ValueError("无效的请求格式。")
            self.send(self.dispatch(path, obj))
        except (ValueError, UnicodeError, KeyError, TypeError, RuntimeError) as exc:
            self.send({"error": str(exc)[:300] if isinstance(exc, (ValueError, RuntimeError)) else "输入格式错误"}, status=400)
        except Exception:
            self.send({"error": "处理失败。请检查文件格式、磁盘空间或重新启动。"}, status=500)

    def media(self, size, params):
        ext = params.get("ext", ["wav"])[0].lower()
        lang = params.get("lang", ["auto"])[0]
        op = params.get("op", ["recognize"])[0]
        if ext not in MEDIA or not re.fullmatch(r"(auto|[a-z]{2,3})", lang) or op not in ("extract", "recognize"):
            raise ValueError("媒体格式、语言或操作不支持。")
        tmp = TemporaryDirectory(prefix="muyu-")
        source = Path(tmp.name) / ("source." + ext)
        try:
            with source.open("wb") as output:
                while size:
                    block = self.rfile.read(min(MB, size))
                    if not block:
                        raise ValueError("文件传输中断。")
                    output.write(block)
                    size -= len(block)

            def work(progress):
                try:
                    if op == "extract":
                        return extract(source)
                    return transcribe.transcribe(source, FFMPEG, WHISPER, lang, progress)
                finally:
                    tmp.cleanup()
            return launch(work)
        except Exception:
            tmp.cleanup()
            raise

    def dispatch(self, path, obj):
        if path == "/info":
            return dict(version=__version__, ffmpeg=bool(FFMPEG),
                        movie=bool(FFMPEG and FFPROBE), ocr=bool(FFMPEG and screenocr.available()),
                        picker=os.name == "nt", initial=self.server.clips.initial,
                        model=language.DEFAULT_MODEL, whisper=(WHISPER / "whisper-cli.exe").exists()
                        or (WHISPER / "whisper-cli").exists())
        if path == "/ping":
            if obj.get("id"):
                self.server.clips.get(obj["id"])
            return {"ok": True}
        if path == "/pick":
            selected = media.pick()
            return self.server.clips.add(selected) if selected else {}
        if path == "/cancel":
            stop = CANCEL.get(obj.get("id"))
            if stop:
                stop.set()
            return {"ok": bool(stop)}
        if path == "/read-track":
            clip = self.server.clips.get(obj.get("id"))
            method, index = obj.get("method"), obj.get("index")
            if method == "sidecar":
                return launch(lambda _: clip.read_sidecar(index))
            if not FFMPEG:
                raise ValueError("未找到 FFmpeg，请安装后重启软件。")
            if method == "track":
                if type(index) is not int or index not in [s["index"] for s in clip.info["tracks"]]:
                    raise ValueError("请选择视频中的文字字幕轨。")
                return launch(lambda _: video.extract(clip.path, FFMPEG, index))
            if method == "ocr":
                if not screenocr.available():
                    raise ValueError("未找到系统文字识别功能。可改用同名字幕文件或语音识别。")
                top, bottom = obj.get("top"), obj.get("bottom")
                if type(top) is not int or type(bottom) is not int or not 0 <= top < bottom <= 100 or bottom-top < 4:
                    raise ValueError("请调整识别区域，至少覆盖画面高度的 4%。")
                return launch(lambda cb, stop: screenocr.scan(clip.path, FFMPEG, clip.info,
                              {"top": top, "bottom": bottom}, cb, stop), cancellable=True)
            if method == "speech":
                lang = obj.get("language", "auto")
                if not isinstance(lang, str) or not re.fullmatch(r"(auto|[a-z]{2,3})", lang):
                    raise ValueError("请选择语音语言。")
                return launch(lambda cb: transcribe.transcribe(clip.path, FFMPEG, WHISPER, lang, cb))
            raise ValueError("请先选择字幕来源。")
        if path in ("/render", "/preview"):
            clip = self.server.clips.get(obj.get("id"))
            if not FFMPEG or not clip.info.get("width"):
                raise ValueError("请先配置 FFmpeg 和 FFprobe，再导入视频。")
            cues = clean(obj.get("cues"))
            options = obj.get("options")
            if (not isinstance(options, dict) or options.get("mode") not in ("burned", "both")
                    or options.get("position") not in ("above", "below")
                    or not all(type(options.get(k)) in (float, int) and a <= options[k] <= b
                               for k, a, b in (("size", 2, 8), ("bottom", 1, 40)))):
                raise ValueError("请检查字幕模式、字号和位置。")
            if not any(row["translation"].strip() for row in cues):
                raise ValueError("请先翻译字幕。")
            if path == "/preview":
                if len(cues) != 1:
                    raise ValueError("请选择一条字幕预览。")
                frame = video.preview(clip.path, FFMPEG, clip.info, cues[0], options)
                return {"jpeg": base64.b64encode(frame).decode("ascii")}

            def render(cb, stop):
                temp = TemporaryDirectory(prefix="muyu-film-", ignore_cleanup_errors=True)
                target = Path(temp.name) / "output.mp4"
                try:
                    video.render(clip.path, FFMPEG, clip.info, cues, options, target, cb, stop)
                    if stop() or not target.is_file() or not target.stat().st_size:
                        raise ValueError("已停止导出。" if stop() else "视频生成失败。")
                    return self.server.clips.finished(target, temp, obj.get("name", "MuYu"))
                except Exception:
                    temp.cleanup()
                    raise
            return launch(render, cancellable=True, movie=True)
        if path == "/job":
            job = TASKS.get(obj.get("id"))
            if not job:
                raise ValueError("任务已过期，请重新操作。")
            return dict(job)
        if path == "/close":
            if WORKERS.locked():
                raise ValueError("任务仍在处理，请等结束后再退出。")
            self.server.running = False
            return {"ok": True}
        if path == "/online":
            if obj.get("consent") is not True:
                raise ValueError("请确认将原文发送给所选服务。")
            if not WORKERS.acquire(blocking=False):
                raise ValueError("上一个任务还在运行，请稍候。")
            try:
                result = online.translate(obj.get("service"), obj.get("texts"),
                                          obj.get("source", "zh"), obj.get("target", "en"))
                return {"translations": result}
            except RuntimeError as exc:
                # online.translate strips upstream request and response details.
                raise ValueError(str(exc)) from None
            finally:
                WORKERS.release()
        cues = clean(obj.get("cues"))
        if path == "/lint":
            return {"issues": subtitles.lint(cues)}
        if path == "/fix":
            return {"cues": subtitles.fix_timing(cues)}
        if path == "/project":
            return {"cues": cues}
        if path == "/export":
            fmt, mode = obj.get("format"), obj.get("mode")
            if fmt not in FORMATS or mode not in ("bilingual", "original", "translation"):
                raise ValueError("没有这个字幕格式或模式。")
            return {"body": subtitles.render_subtitles(cues, fmt, mode)}
        if path == "/ai":
            if obj.get("consent") is not True:
                raise ValueError("请先确认发送字幕。")
            return launch(lambda cb: language.process(cues, obj["task"], obj["target"],
                                                       obj["key"], obj["model"], cb))
        raise ValueError("无此功能。")


def create_server(port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.host = "127.0.0.1:" + str(server.server_port)
    server.timeout = .6
    server.running = True
    server.clips = media.Storage(FFPROBE)
    server.last_seen = time.monotonic()
    return server


def main():
    cli = argparse.ArgumentParser(description="幕语 MuYu 字幕工作台")
    cli.add_argument("--port", type=int, default=0)
    cli.add_argument("--no-browser", action="store_true")
    cli.add_argument("video", nargs="?", type=Path, help="打开视频并查找同名字幕")
    args = cli.parse_args()
    with create_server(args.port) as server:
        if args.video:
            server.clips.initial = server.clips.add(args.video)
        url = "http://" + server.host + "/"
        print("MuYu - " + url, flush=True)
        print("Keep this window open while using MuYu. Ctrl+C to quit.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            while server.running:
                server.handle_request()
                now = time.monotonic()
                server.clips.expire()
                for k, job in list(TASKS.items()):
                    if job.get("expires", now+1) < now:
                        TASKS.pop(k, None)
                if not args.no_browser and not WORKERS.locked() and now-server.last_seen > 600:
                    break
        except KeyboardInterrupt:
            pass
        finally:
            for stop in list(CANCEL.values()):
                stop.set()
            server.clips.expire(force=True)


if __name__ == "__main__":
    main()

