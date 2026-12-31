"""Offline tests for both keyless translation services."""

from io import BytesIO
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

import app
from muyu import online


def reply(**data):
    return BytesIO(json.dumps(data).encode())


class OnlineTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(online, "build_opener")
        self.addCleanup(patcher.stop)
        self.open = patcher.start().return_value.open
        # Exercise the dispatcher without binding a socket.
        self.handler = app.Handler.__new__(app.Handler)

    def test_both_services_require_explicit_consent(self):
        for service in ("mymemory", "libre"):
            for consent in ({}, {"consent": False}, {"consent": 1}, {"consent": "true"}):
                with self.subTest(service=service, consent=consent), self.assertRaises(ValueError):
                    self.handler.dispatch("/online", {"service": service, "texts": ["你好"], **consent})
        self.open.assert_not_called()

    def test_mymemory_encodes_only_the_segment_and_decodes_entities(self):
        text = "问" * 164 + " A+B & C"  # Exactly 500 UTF-8 bytes.
        self.open.return_value = reply(responseStatus=200, quotaFinished=False,
                                       responseData={"translatedText": "It&#39;s A+B &amp; C."})
        result = self.handler.dispatch("/online", {
            "service": "mymemory", "texts": [text], "consent": True,
            "key": "unused", "filename": "test.srt", "start": 1200,
        })
        self.assertEqual(result, {"translations": ["It's A+B & C."]})
        self.open.assert_called_once()
        request = self.open.call_args.args[0]
        url = urlsplit(request.full_url)
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual((url.scheme, url.netloc, url.path), ("https", "api.mymemory.translated.net", "/get"))
        self.assertEqual(parse_qs(url.query), {"q": [text], "langpair": ["zh-CN|en"], "mt": ["1"]})
        self.assertIsNone(request.get_header("Authorization"))

    def test_libre_sends_one_json_batch_and_preserves_order(self):
        texts = [f"第{i}条" for i in range(1, 13)]
        translations = [f"Line {i}" for i in range(1, 13)]
        self.open.return_value = reply(translatedText=translations)
        result = self.handler.dispatch("/online", {"service": "libre", "texts": texts, "consent": True})
        self.assertEqual(result, {"translations": translations})
        self.open.assert_called_once()
        request = self.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, "https://translate.adminforge.de/translate")
        self.assertEqual(json.loads(request.data), {"q": texts, "source": "zh-Hans", "target": "en", "format": "text"})
        self.assertIsNone(request.get_header("Authorization"))

    def test_language_pair_mapping(self):
        self.open.return_value = reply(responseStatus=200, responseData={"translatedText": "歡迎！"})
        translations = online.translate("mymemory", ["Welcome!"], source="en", target="zh-Hant")
        self.assertEqual(translations, ["歡迎！"])
        url = urlsplit(self.open.call_args.args[0].full_url)
        self.assertEqual(parse_qs(url.query)["langpair"], ["en|zh-TW"])
        self.open.return_value = reply(translatedText=["おはよう。"])
        result = self.handler.dispatch("/online", {
            "service": "libre", "texts": ["早上好。"], "source": "zh", "target": "ja", "consent": True,
        })
        self.assertEqual(result["translations"], ["おはよう。"])
        self.assertEqual(json.loads(self.open.call_args.args[0].data),
                         {"q": ["早上好。"], "source": "zh-Hans", "target": "ja", "format": "text"})

    def test_invalid_directions_blocked_before_network(self):
        for source, target in (("ja", "ja"), ([], "en"), ("zh", None), ("zh", "ja|es"),
                               ("unknown", "de"), ("en", "fr&q=other")):
            with self.subTest(source=source, target=target), self.assertRaises(ValueError):
                online.translate("mymemory", ["Hello"], source, target)
        self.open.assert_not_called()

    def test_invalid_batches_are_rejected_before_sending(self):
        for service in ("mymemory", "libre"):
            for texts in (None, "你好", [], [1], ["  "], ["你\n好"], ["问" * 167]):
                with self.subTest(service=service, texts=texts), self.assertRaises(ValueError):
                    online.translate(service, texts)
        for service, texts in (("https://other.invalid", ["你好"]), ("mymemory", ["好"] * 2),
                               ("libre", ["好"] * 13), ("libre", ["好", ""])):
            with self.subTest(service=service, texts=texts), self.assertRaises(ValueError):
                online.translate(service, texts)
        self.open.assert_not_called()

    def test_quota_invalid_text_and_misaligned_responses_fail_without_fallback(self):
        for service, responses in (
            ("mymemory", [
                reply(responseStatus=200, quotaFinished=True, responseData={"translatedText": "private"}),
                reply(responseStatus=429, responseDetails="private"),
                reply(responseStatus=200, responseData={"translatedText": "MYMEMORY WARNING: private"}),
                reply(responseStatus=200, responseData={"translatedText": None}),
            ]),
            ("libre", [
                reply(translatedText=[]), reply(translatedText=["extra", "private"]),
                reply(translatedText="private"), reply(translatedText=["  "]),
                reply(translatedText=["private\n\n123"]), reply(error="private"),
            ]),
        ):
            for response in [*responses, BytesIO(b"not JSON"), BytesIO(b"[]")]:
                with self.subTest(service=service, response=response.getvalue()):
                    self.open.reset_mock()
                    self.open.return_value = response
                    with self.assertRaises(RuntimeError) as caught:
                        online.translate(service, ["你好"])
                    self.assertNotIn("private", str(caught.exception))
                    self.open.assert_called_once()

    def test_network_errors_do_not_disclose_text_or_switch_services(self):
        for service in ("mymemory", "libre"):
            for error in (HTTPError("https://example.invalid/?q=private", 429, "private", {}, BytesIO()),
                          URLError("private"), TimeoutError("private")):
                with self.subTest(service=service, error=error):
                    self.open.reset_mock()
                    self.open.side_effect = error
                    with self.assertRaises(RuntimeError) as caught:
                        online.translate(service, ["private"])
                    self.assertNotIn("private", str(caught.exception))
                    self.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
