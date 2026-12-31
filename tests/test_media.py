"""Local video import and frame preview, independent of codecs and Windows."""
import base64
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import app
from muyu import media, video


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.movie = Path(self.tmp.name).resolve() / "晚风.01.mp4"
        self.movie.write_bytes(b"0123456789")
        self.clips = media.Storage(Path("fake-ffprobe"))
        self.addCleanup(self.clips.expire, force=True)
        self.handler = SimpleNamespace(server=SimpleNamespace(clips=self.clips))
        self.metadata = dict(width=640, height=360, duration=5.0,
                             tracks=[dict(index=4, language="zh", title="中文")])
        for mock in (patch.object(video, "probe", return_value=self.metadata),
                     patch.object(app, "FFMPEG", Path("fake-ffmpeg"))):
            mock.start()
            self.addCleanup(mock.stop)

    def dispatch(self, endpoint, **params):
        return app.Handler.dispatch(self.handler, endpoint, params)

    def test_picker_finds_matching_subtitles_and_exposes_only_names(self):
        for suffix in (".zh.srt", ".srt"):
            self.movie.with_suffix(suffix).write_text(
                "1\n00:00:00,100 --> 00:00:02,200\n晚风\n", encoding="utf8")
        self.movie.with_name("晚风.02.srt").write_text("", encoding="utf8")
        with patch.object(media, "pick", side_effect=[None, self.movie]):
            self.assertEqual(self.dispatch("/pick"), {})
            clip = self.dispatch("/pick")
        self.assertEqual(clip["sidecars"], ["晚风.01.srt", "晚风.01.zh.srt"])
        self.assertNotIn(self.movie.parent.name, json.dumps(clip))
        self.assertRegex(clip["id"], r"^[0-9a-f]{48}$")
        selected = self.clips.get(clip["id"])
        row = selected.read_sidecar(0)[0]
        self.assertEqual((row["start"], row["end"], row["text"]), (100, 2200, "晚风"))
        for index in (-1, 2, False, "0"):
            with self.subTest(index=index), self.assertRaises(ValueError):
                selected.read_sidecar(index)

    def test_dropped_clip_is_temporary_and_does_not_search_siblings(self):
        clip = self.clips.upload("mp4", BytesIO(b"abcd"), 4)
        self.assertFalse(clip["sidecars"])
        item = self.clips.get(clip["id"])
        self.addCleanup(item.temp.cleanup)
        self.assertEqual(item.path.read_bytes(), b"abcd")
        item.last -= 3601
        self.clips.expire()
        with self.assertRaises(ValueError):
            self.clips.get(clip["id"])
        for ext, size in (("mp4", 5), ("mp4", 0), ("mp4", 2048*media.MB + 1), ("txt", 2)):
            with self.subTest(ext=ext, size=size), self.assertRaises(ValueError):
                self.clips.upload(ext, BytesIO(b"abcd"), size)

    def test_seeking_and_unsatisfiable_ranges(self):
        key = self.clips.add(self.movie)["id"]
        for request, interval, payload in (("2-4", "2-4", b"234"), ("8-", "8-9", b"89"),
                                           ("-3", "7-9", b"789"), ("9-20", "9-9", b"9")):
            response = Mock(headers={"Range": "bytes=" + request}, wfile=BytesIO())
            self.clips.stream(response, key)
            response.send_response.assert_called_once_with(206)
            response.send_header.assert_any_call("Content-Range", "bytes " + interval + "/10")
            self.assertEqual(response.wfile.getvalue(), payload)
        for request in ("4-2", "10-", "-0", "-", "1-2,7-8"):
            response = Mock(headers={"Range": "bytes=" + request})
            self.clips.stream(response, key)
            response.send.assert_called_once_with(b"", status=416, extra={"Content-Range": "bytes */10"})

    def test_download_is_not_an_input_handle(self):
        key = self.clips.finished(self.movie, None, "晚风")
        response = Mock(headers={}, wfile=BytesIO())
        self.clips.stream(response, key)
        headers = dict(c.args for c in response.send_header.call_args_list)
        self.assertTrue(headers["Content-Disposition"].startswith("attachment;"))
        for invalid in (key, str(self.movie), None, []):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.clips.get(invalid)

    @patch.object(app, "launch", side_effect=lambda action, **kw: action(None))
    @patch.object(video, "extract", return_value=["selected"])
    def test_subtitle_track_uses_absolute_stream_index(self, extract, launch):
        params = dict(id=self.clips.add(self.movie)["id"], method="track")
        for index in (0, 1, True, "4", -1):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.dispatch("/read-track", **params, index=index)
        launch.assert_not_called()
        self.assertEqual(self.dispatch("/read-track", **params, index=4), ["selected"])
        extract.assert_called_once_with(self.movie, app.FFMPEG, 4)

    @patch.object(app.screenocr, "available", return_value=True)
    @patch.object(app, "launch")
    def test_ocr_rejects_invalid_crop_before_starting(self, launch, _):
        params = dict(id=self.clips.add(self.movie)["id"], method="ocr")
        for top, bottom in ((85, 88), (91, 88), (-1, 90), (85, 101), (True, 90)):
            with self.subTest(top=top, bottom=bottom), self.assertRaises(ValueError):
                self.dispatch("/read-track", **params, top=top, bottom=bottom)
        launch.assert_not_called()
        self.dispatch("/read-track", **params, top=80, bottom=98)
        self.assertTrue(launch.call_args.kwargs["cancellable"])

    @patch.object(video, "preview", return_value=b"\xff\xd8test\xff\xd9")
    def test_preview_validates_one_translated_row_and_passes_layout(self, preview):
        key = self.clips.add(self.movie)["id"]
        options = dict(mode="burned", position="below", size=5.1, bottom=3)
        cue = dict(start=200, end=800, text="晚风", translation="Evening breeze")
        for rows in ([], [cue, cue], [dict(cue, translation=" ")], [dict(cue, end=True)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.dispatch("/preview", id=key, cues=rows, options=options)
        for override in ({"size": True}, {"bottom": 41}, {"mode": "bad"}, {"position": "bad"}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.dispatch("/preview", id=key, cues=[cue], options=dict(options, **override))
        preview.assert_not_called()
        result = self.dispatch("/preview", id=key, cues=[cue], options=options)
        self.assertEqual(base64.b64decode(result["jpeg"]), preview.return_value)
        preview.assert_called_once_with(self.movie, app.FFMPEG, self.metadata, dict(cue, id=1), options)


if __name__ == "__main__":
    unittest.main()
