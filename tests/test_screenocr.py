"""Frame voting tests do not require Windows or a local OCR language pack."""
import unittest
from unittest.mock import patch

from muyu import screenocr


class ScreenOCR(unittest.TestCase):
    def group(self, rows):
        return screenocr._group(iter(rows), 10000)

    def test_distinct_short_lines(self):
        rows = [["下 雨 了。"]] * 3 + [["下雪了。"]] * 3
        cues = self.group(rows)
        self.assertEqual([c["text"] for c in cues], ["下雨了。", "下雪了。"])
        self.assertEqual(cues[0]["end"], cues[1]["start"])

    def test_one_vote_per_frame(self):
        self.assertEqual(self.group([["没有", "没有。"]]), [])
        rows = [["一只鸟", "一只鸟"]] * 2 + [["一只鸟", "一只猫"]] + [["一只猫"]] * 3
        self.assertEqual([c["text"] for c in self.group(rows)], ["一只鸟", "一只猫"])

    def test_shared_truncated_reading(self):
        rows = [["他们来了", "来了"]] * 3 + [["她们来了", "来了"]] * 3
        self.assertEqual([c["text"] for c in self.group(rows)], ["他们来了", "她们来了"])

    def test_bridge_single_misread_or_blank(self):
        for noise in ("", "走吧呀", "孤立"):
            with self.subTest(noise=noise):
                cues = self.group([["走吧啊"], [noise], ["走吧啊"]])
                self.assertEqual([c["text"] for c in cues], ["走吧啊"])

    def test_same_line_after_pause(self):
        rows = [["你好"]] * 3 + [[""]] * 4 + [["你好"]] * 3
        cues = self.group(rows)
        self.assertEqual(len(cues), 2)
        self.assertLess(cues[0]["end"], cues[1]["start"])

    def test_drop_non_chinese_and_clip_end(self):
        rows = [["Watermark", "1234"]] * 2 + [["中 文， A B C"]] * 2
        cues = screenocr._group(rows, 1250)
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["text"], "中文，A B C")
        self.assertEqual(cues[0]["end"], 1250)

    @patch.object(screenocr, "available", return_value=True)
    def test_reject_invalid_band(self, _):
        with self.assertRaisesRegex(ValueError, "3%"):
            screenocr.scan(None, None, {}, {"top": 80, "bottom": 82}, None, None)


if __name__ == "__main__":
    unittest.main()
