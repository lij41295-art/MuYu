"""Video bridge checks. Native round trip runs only when both tools are present."""
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from muyu import video


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
ROW = dict(id=1, start=0, end=950, text="天高水远", translation="Sky and sea.")
INFO = dict(width=1280, height=720, duration=2.0)


class VideoTests(unittest.TestCase):
    def test_probe_filters_bitmap_captions_and_covers_and_handles_rotation(self):
        sample = {"format": {"duration": "4.125"}, "streams": [
            dict(index=0, codec_type="video", disposition={"attached_pic": 1}),
            dict(index=1, codec_type="video", width=1080, height=720,
                 side_data_list=[{"rotation": -90}]),
            dict(index=2, codec_type="subtitle", codec_name="hdmv_pgs_subtitle"),
            dict(index=3, codec_type="subtitle", codec_name="subrip",
                 tags={"language": "eng", "title": "English"}),
        ]}
        with patch.object(video, "_read", return_value=json.dumps(sample).encode()) as read:
            info = video.probe(Path(__file__), Path("ffprobe"))
        self.assertEqual((info["width"], info["height"], info["duration"]), (720, 1080, 4.125))
        self.assertEqual(info["tracks"], [dict(index=3, language="eng", title="English")])
        args = read.call_args.args[0]
        self.assertEqual(args[args.index("-protocol_whitelist") + 1], "file")
        self.assertNotIn("concat", args[args.index("-format_whitelist") + 1])
        with self.assertRaises(ValueError):
            video.extract(Path(__file__), Path("ffmpeg"), "1:2")

    def test_render_does_not_duplicate_burned_text(self):
        row = dict(ROW, translation=r"Path \N {\fs250} here")
        ass = video._ass(INFO, [row], {"mode": "burned"})
        self.assertNotIn(ROW["text"], ass)
        self.assertNotIn(r"\fs250", ass)
        self.assertNotIn(r"\N", ass)
        self.assertIn("Path", ass)
        self.assertIn("0:00:00.00,0:00:00.95", ass)

    def test_original_and_translation_swap(self):
        for position in ("above", "below"):
            ass = video._ass(INFO, [ROW], {"mode": "both", "position": position})
            def y(text):
                event = next(line for line in ass.splitlines() if line.endswith(text))
                return float(re.search(r"\\pos\([\d.]+,([\d.]+)\)", event)[1])
            self.assertEqual(y(ROW["text"]) < y(ROW["translation"]), position == "below")

    def test_long_lines_and_unspaced_writing(self):
        for text in ["The sky is blue. " * 8, "日本語한국어中文" * 10, "X" * 260]:
            lines, size = video._wrap(text, 51, 1200, True)
            self.assertGreater(len(lines), 1)
            self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", ""))
            self.assertTrue(all(sum(map(video._width, line)) * size <= 1200.01 for line in lines))

    def test_reject_invalid_settings_and_missing_translation(self):
        for options in [{"mode": "bad"}, {"position": "unknown"}, {"size": None},
                        {"size": float("nan")}, {"bottom": True}, {"bottom": 41}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                video._ass(INFO, [ROW], options)
        for row in [dict(ROW, translation=""), dict(ROW, start=-1), dict(ROW, end=0),
                    dict(ROW, start=5000, end=6000)]:
            with self.assertRaises(ValueError):
                video._ass(INFO, [row], {})

    def test_cancel_before_start_and_preserve_existing_file(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "result.mp4"
            with self.assertRaises(RuntimeError):
                video.render(Path(__file__), Path("ffmpeg"), INFO, [ROW], {}, output, print, lambda: True)
            self.assertFalse(output.exists())
            output.write_bytes(b"old file")
            with self.assertRaises(ValueError):
                video.render(Path(__file__), Path("ffmpeg"), INFO, [ROW], {}, output, print, lambda: False)
            self.assertEqual(output.read_bytes(), b"old file")


@unittest.skipUnless(FFMPEG and FFPROBE, "FFmpeg and FFprobe are optional")
class NativeRoundTrip(unittest.TestCase):
    def test_keeps_aac_and_timing(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path, out = folder / "字幕 [1].mp4", folder / "result.mp4"
            srt = folder / "sub.srt"
            srt.write_text("1\n00:00:00,000 --> 00:00:00,950\n天高水远\n", encoding="utf8")
            def ff(*args):
                return subprocess.check_output([FFMPEG, "-nostdin", "-v", "error", *args],
                                               timeout=20, creationflags=video._HIDDEN)
            ff("-f", "lavfi", "-i", "color=c=black:s=512x288:r=24:d=1",
               "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1", "-i", str(srt),
               "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "libx264",
               "-c:a", "aac", "-c:s", "mov_text", str(path))
            info = video.probe(path, Path(FFPROBE))
            rows = video.extract(path, Path(FFMPEG), info["tracks"][0]["index"])
            self.assertEqual(rows, [dict(ROW, translation="")])
            progress = []
            video.render(path, Path(FFMPEG), info, [ROW], {}, out, progress.append, lambda: False)
            self.assertEqual(progress[-1], 100)
            self.assertEqual(progress, sorted(progress))
            result = video.probe(out, Path(FFPROBE))
            self.assertEqual(result["tracks"], [])
            for key in ("width", "height", "duration", "audio_codec"):
                self.assertEqual(info[key], result[key])
            def audio(p):
                return ff("-i", str(p), "-map", "0:a", "-c:a", "copy", "-f", "hash", "pipe:1")
            self.assertEqual(audio(path), audio(out))
            frame = ff("-i", str(out), "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1")
            self.assertGreater(max(frame[512*200:]), 180)
            self.assertLess(max(frame[:512*160]), 20)
