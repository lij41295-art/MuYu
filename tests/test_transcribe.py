"""Speech adapter tests requiring neither a model nor an API key."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from muyu.transcribe import _prepare, _read_results, transcribe


class LocalSpeech(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write_wav(self, rate=16000, size=32000):
        source = self.root / "sample.wav"
        with wave.open(str(source), "wb") as out:
            out.setparams((1, 2, rate, 0, "NONE", "NONE"))
            out.writeframes(b"\0" * size)
        return source

    def test_predecoded_wav(self):
        self.assertEqual(_prepare(self.write_wav(), None, self.root), 1000)

    def test_unsupported_rate(self):
        with self.assertRaises(ValueError):
            _prepare(self.write_wav(8000), None, self.root)

    def test_too_short(self):
        with self.assertRaises(ValueError):
            _prepare(self.write_wav(size=1600), None, self.root)

    def test_no_tool(self):
        with self.assertRaisesRegex(ValueError, "whisper-cli"):
            transcribe(self.write_wav(), None, self.root)

    def test_clip_and_trim(self):
        path = self.root / "out.json"
        path.write_text(json.dumps({"transcription": [
            {"text": " 中文 ", "offsets": {"from": -30, "to": 800}},
            {"text": "English", "offsets": {"from": 700, "to": 1200}},
            {"text": "drop", "offsets": {"from": 1200, "to": 1500}},
        ]}), encoding="utf-8")
        cues = _read_results(path, 1000)
        self.assertEqual([("中文", 0, 800), ("English", 800, 1000)],
                         [(c["text"], c["start"], c["end"]) for c in cues])

    def test_empty_audio(self):
        path = self.root / "out.json"
        path.write_text('{"transcription":[]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "人声"):
            _read_results(path, 1000)


if __name__ == "__main__":
    unittest.main()

