"""All requests use a mock opener. No account or network access is required."""

import json
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from muyu import language


def cue(index, text):
    return {
        "id": index, "start": index * 1000, "end": index * 1000 + 950,
        "text": text, "translation": "已有译文",
    }


def reply(text, status="completed", kind="output_text"):
    return BytesIO(json.dumps({
        "status": status,
        "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "content": [{"type": kind, "text": text}]},
        ],
    }).encode())


class LanguageTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(language, "build_opener")
        self.addCleanup(patcher.stop)
        self.open = patcher.start().return_value.open
        self.key = "test-local-placeholder"

    def test_translation_by_key_without_timing_or_other_fields(self):
        source = [cue(4, "你好"), cue(9, "\t"), cue(12, "世界")]
        self.open.return_value = reply('{"L2":"world","L1":"hello"}')
        progress = []
        result = language.process(source, "translate", "英语", self.key, progress=progress.append)
        self.assertEqual([0, 100], progress)
        self.assertEqual([dict(source[0], translation="hello"), source[1],
                          dict(source[2], translation="world")], result)
        self.assertIsNot(result[1], source[1])
        self.assertEqual("已有译文", source[0]["translation"])

        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + self.key)
        self.assertNotIn(self.key.encode(), request.data)
        payload = json.loads(request.data)
        self.assertIs(payload["store"], False)
        self.assertEqual(payload["model"], language.DEFAULT_MODEL)
        self.assertEqual(
            {"target_language": "英语", "lines": {"L1": "你好", "L2": "世界"}},
            json.loads(payload["input"]),
        )
        schema = payload["text"]["format"]
        self.assertIs(schema["strict"], True)
        self.assertEqual(schema["schema"]["required"], ["L1", "L2"])
        self.assertIs(schema["schema"]["additionalProperties"], False)

    def test_proofreading_preserves_translation_and_ignores_target(self):
        source = cue(15, "Its here.")
        self.open.return_value = reply(json.dumps({"L1": "It's here."}))
        result = language.process([source], "proofread", None, self.key, model="custom-model")
        self.assertEqual(result, [dict(source, text="It's here.")])
        self.assertEqual(source["text"], "Its here.")
        payload = json.loads(self.open.call_args.args[0].data)
        self.assertEqual(payload["model"], "custom-model")
        self.assertNotIn("reasoning", payload)
        self.assertNotIn("target_language", json.loads(payload["input"]))

    def test_batches_cap_both_length_and_number(self):
        source = [cue(i, str(i)) for i in range(41)] + [cue(50, "x" * 3500)]
        counts = []

        def echo(request, timeout):
            lines = json.loads(json.loads(request.data)["input"])["lines"]
            counts.append(len(lines))
            return reply(json.dumps(lines))

        self.open.side_effect = echo
        updates = []
        result = language.process(source, "proofread", "", self.key, progress=updates.append)
        self.assertEqual(result, source)
        self.assertEqual(counts, [40, 1, 1])
        self.assertEqual(updates, [0, 33, 66, 100])

    def test_invalid_input_or_blank_does_not_send(self):
        source = [cue(1, "字幕")]
        for args in [
            (source, "edit", "", self.key),
            (source, "translate", "", self.key),
            (source, "proofread", "", "  "),
            (source, "proofread", "", self.key + "\r\nX: header"),
            (source, "proofread", "", self.key, "not a model"),
            (source * 41 + [cue(42, "x" * 3501)], "proofread", "", self.key),
        ]:
            with self.assertRaises(ValueError):
                language.process(*args)
        self.assertEqual([], language.process([], "proofread", "", self.key))
        blank = [cue(1, "  ")]
        self.assertEqual(blank, language.process(blank, "translate", "英文", self.key))
        self.open.assert_not_called()

    def test_invalid_results_are_rejected(self):
        for response in [
            BytesIO(b"not-json"), reply("not-json"), reply("{}"), reply("[]"),
            reply('{"L1":null}'), reply('{"L1":"  "}'), reply('{"L1":"ok","L1":"no"}'),
            reply('{"L1":"a","L2":"extra"}'), reply('{"L1":"a\\n\\nb"}'),
            reply('{"L1":"\\ud800"}'), reply("{}", status="incomplete"),
            reply("no", kind="refusal"), BytesIO(b"x" * (language._MAX_RESPONSE_BYTES + 1)),
        ]:
            self.open.return_value = response
            with self.assertRaises(RuntimeError):
                language.process([cue(1, "original")], "proofread", "", self.key)

    def test_second_batch_failure_never_mutates_input(self):
        source = [cue(1, "x" * 3500), cue(2, "text")]
        self.open.side_effect = [reply('{"L1":"first"}'), URLError("network")]
        with self.assertRaises(RuntimeError):
            language.process(source, "translate", "中文", self.key)
        self.assertEqual(source[0]["translation"], "已有译文")
        self.assertEqual(self.open.call_count, 2)

    def test_http_errors_do_not_echo_secret_or_retry(self):
        errors = [
            HTTPError("https://api.openai.com", code, self.key, {}, BytesIO(self.key.encode()))
            for code in [302, 400, 401, 403, 404, 429, 503]
        ]
        errors.extend([TimeoutError(self.key), URLError(self.key), URLError(TimeoutError(self.key))])
        for error in errors:
            self.open.reset_mock()
            self.open.side_effect = error
            with self.assertRaises(RuntimeError) as ctx:
                language.process([cue(1, "hello")], "translate", "中文", self.key)
            self.assertNotIn(self.key, str(ctx.exception))
            self.assertRegex(str(ctx.exception), "[一-龥]")
            self.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
