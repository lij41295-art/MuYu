"""Run from the project root with python -m unittest discover -s tests."""
import copy
import random
import unittest

from muyu.subtitles import fix_timing, lint, parse_subtitles, render_subtitles


def cue(start=1000, end=2500, text="你好", translation="", n=1):
    return dict(id=n, start=start, end=end, text=text, translation=translation)


class ImportTests(unittest.TestCase):
    def test_srt_encodings_and_line_endings(self):
        source = "41\r\n00:00:01,000 --> 00:00:02,500\r\n你好\r\n"
        for encoding in ("utf-8-sig", "utf-16", "utf-16-be", "utf-32", "gbk"):
            with self.subTest(encoding=encoding):
                self.assertEqual(parse_subtitles(source.encode(encoding), "A.SRT"), [cue()])

    def test_multiline_decimal_places_and_markup(self):
        source = ("0:00:01.0-->0:00:02.50\n<i>Me &amp; you</i><br />&lt;b&gt;\n"
                  "\n00:02.501 --> 00:03.001\n2 < 3\n4 > 1\n")
        self.assertEqual(parse_subtitles(source.encode(), "x.srt"), [
            cue(text="Me & you\n<b>"), cue(2501, 3001, "2 < 3\n4 > 1", n=2),
        ])

    def test_webvtt(self):
        source = (
            "WEBVTT example\nKind: captions\nLanguage: zh-CN\n\n"
            "NOTE do not parse cue-like lines in comments\n00:00.100 --> 00:00.950\n\n"
            "STYLE\n::cue {color:red}\n\nREGION\nid:top\n\n"
            "speaker-01\n00:01.000 --> 00:02.500 line:33% align:start\n"
            "<v Lee><c.red>你<00:02.0>好</c></v>\n"
        )
        self.assertEqual(parse_subtitles(source.encode(), "m.vtt"), [cue()])

    def test_back_to_back_and_empty(self):
        src = "1\n00:01.000 --> 00:02.500\nA\n2\n00:02.500 --> 00:03.000\n\n"
        self.assertEqual(parse_subtitles(src.encode(), "srt"), [
            cue(text="A"), cue(2500, 3000, "", n=2),
        ])
        self.assertEqual(parse_subtitles(b"00:01.000 --> 00:02.500\n1 --> 2", "srt"),
                         [cue(text="1 --> 2")])

    def test_ass_event_formats_and_commas(self):
        src = (
            "[V4+ Styles]\nFormat: Name, Fontname\n[Events]\n"
            "Format: Layer,Start,Text,End,Style\n"
            "Comment: 0,0:00:00.00,not a cue,0:00:01.00,Default\n"
            r"Dialogue: 0,0:00:01.00,{\i1}Hi, there!{\i0}\N你好,0:00:02.50,Default"
        )
        self.assertEqual(parse_subtitles(src.encode(), "m.ass"), [cue(text="Hi, there!\n你好")])

    def test_ssa_default_format(self):
        src = r"Dialogue: Marked=0,0:00:01.00,0:00:02.50,Default,,0,0,0,,one\htwo\nthree"
        self.assertEqual(parse_subtitles(src.encode(), "m.ssa"), [cue(text="one\u00a0two\nthree")])

    def test_reject_malformed_files(self):
        for filename, data in [
            ("a.srt", b""), ("a.srt", b"\xff\xfeA"), ("a.vtt", b"WEBVTT\n"),
            ("a.srt", b"00:81.000 --> 00:03.000\nBad"),
            ("a.srt", b"1\n00:00:05.0 --> 00:00:06.0\nGood\n\n2\nbroken\nBad"),
            ("a.ass", b"[Events]\nFormat: Name,End\nDialogue: a,b"),
            ("a.ass", b"[Events]\nDialogue: a,b"),
            ("a.txt", b"unstructured text"),
        ]:
            with self.subTest(filename=filename, data=data), self.assertRaisesRegex(ValueError, "[\u4e00-\u9fff]"):
                parse_subtitles(data, filename)


class ExportTests(unittest.TestCase):
    def test_modes_fallback_and_no_mutation(self):
        rows = [cue(translation="Hello"), cue(3000, 4000, "再见", " ", 2)]
        before = copy.deepcopy(rows)
        self.assertEqual(render_subtitles(rows, ".TXT"), "你好\n再见\n")
        self.assertEqual(render_subtitles(rows, "txt", "translation"), "Hello\n再见\n")
        self.assertEqual(render_subtitles(rows, "txt", "bilingual"), "你好\nHello\n再见\n")
        for fmt in ("srt", "vtt", "ass"):
            export = render_subtitles(rows, fmt, "bilingual")
            self.assertEqual(parse_subtitles(export.encode(), fmt), [
                cue(text="你好\nHello"), cue(3000, 4000, "再见", n=2),
            ])
        self.assertEqual(rows, before)

    def test_round_trip_punctuation_and_escapes(self):
        text = "<b> &amp; 2 > 1, \"猫\"\n" + r"C:\New\note\hello\{x\} {\i1} {plain}"
        for fmt in ("srt", "vtt", "ass"):
            with self.subTest(fmt=fmt):
                exported = render_subtitles([cue(text=text)], fmt)
                self.assertEqual(parse_subtitles(exported.encode(), fmt), [cue(text=text)])
        self.assertNotIn(r"{\i1}", render_subtitles([cue(text=text)], "ass"))

    def test_ass_centiseconds_and_subcentisecond_duration(self):
        exported = render_subtitles([cue(59_996, 60_000)], "ass")
        self.assertIn("0:01:00.00,0:01:00.01", exported)

    def test_vtt_format_and_escape_arrow(self):
        vtt = render_subtitles([cue(text="A --> B")], "vtt")
        self.assertEqual(vtt, "WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nA --&gt; B\n")
        self.assertEqual(render_subtitles([cue()]), "1\n00:00:01,000 --> 00:00:02,500\n你好\n")

    def test_reject_invalid_export(self):
        for rows, fmt, mode in [
            ([], "srt", "original"), ([cue()], "html", "original"),
            ([cue()], "txt", "unknown"), ([cue(-5)], "srt", "original"),
            ([cue(2000, 2000)], "ass", "translation"),
            ([cue(False)], "vtt", "original"), ([cue(text=42)], "srt", "original"),
            ([None], "srt", "original"),
        ]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                render_subtitles(rows, fmt, mode)


class TimingTests(unittest.TestCase):
    def test_diagnostics_keep_input_indices(self):
        rows = [cue(100, 600), cue(0, 5000), cue(900, 1400), cue(5000, 6000)]
        issues = lint(rows)
        self.assertEqual([(x["index"], x["code"]) for x in issues], [
            (0, "overlap"), (1, "order"), (2, "overlap"),
        ])
        self.assertTrue(all(x["message"] for x in issues))

    def test_invalid_times_and_readability(self):
        rows = [cue(-1, -5, ""), cue(0, 450, "甲\n乙\n丙"), cue(500, 12_000, "字" * 25)]
        self.assertEqual({x["code"] for x in lint(rows)}, {
            "negative", "duration", "empty", "short", "line_count", "long", "line_length",
        })

    def test_no_overlap_at_touching_edge(self):
        rows = [cue(0, 2000), cue(2000, 3000, "B", n=2)]
        self.assertEqual(lint(rows), [])
        self.assertEqual(fix_timing(rows), rows)
        self.assertEqual(fix_timing([]), [])

    def test_trim_earlier_and_keep_extra_metadata(self):
        rows = [cue(1400, 2500, "晚", n=2), dict(cue(0, 2000), speaker="A")]
        self.assertEqual(fix_timing(rows), [dict(cue(0, 1400), speaker="A"), rows[0]])

    def test_randomized_repairs_are_stable_and_non_destructive(self):
        rng = random.Random(41)
        rows = [cue(rng.randrange(-3, 150) * 100, rng.randrange(-6, 150) * 100, str(i), "译文", i)
                for i in range(150)]
        before = copy.deepcopy(rows)
        fixed = fix_timing(rows)
        self.assertEqual(fixed, fix_timing(fixed))
        self.assertEqual(rows, before)
        self.assertEqual([(r["id"], r["text"], r["translation"]) for r in fixed],
                         [(r["id"], r["text"], r["translation"]) for r in sorted(rows, key=lambda r: r["start"])])
        self.assertTrue(all(0 <= row["start"] < row["end"] for row in fixed))
        self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(fixed, fixed[1:])))
        self.assertTrue(all(a is not b for a, b in zip(rows, fixed)))


if __name__ == "__main__":
    unittest.main()
