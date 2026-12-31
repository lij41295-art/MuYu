"""Opt-in subtitle translation. Never redirect subtitle text or switch services."""

import html
from http.client import HTTPException
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from . import __version__
from .language import _NoRedirect


_PROVIDERS = {"mymemory": ("MyMemory", 1), "libre": ("LibreTranslate", 12)}
_LANGUAGES = frozenset("zh zh-Hant en ja ko fr de es it pt ru vi tr".split())
_CODES = {
    "mymemory": {"zh": "zh-CN", "zh-Hant": "zh-TW"},
    "libre": {"zh": "zh-Hans"},
}
_MAX_BYTES = 256 * 1024
_UNSAFE = re.compile(r"[\x00-\x08\x0a-\x1f\x7f\x85\u2028\u2029\ud800-\udfff]")
_QUOTA = "免费额度已用完或请求过于频繁，请稍后再试。"


def _request(service: str, texts: list[str], source: str, target: str) -> Request:
    codes = _CODES[service]
    source, target = codes.get(source, source), codes.get(target, target)
    headers = {"User-Agent": f"MuYu/{__version__} subtitle editor", "Accept": "application/json",
               "Cache-Control": "no-store"}
    if service == "mymemory":
        query = urlencode({"q": texts[0], "langpair": f"{source}|{target}", "mt": 1})
        return Request("https://api.mymemory.translated.net/get?" + query, headers=headers)
    headers["Content-Type"] = "application/json"
    body = json.dumps({"q": texts, "source": source, "target": target, "format": "text"})
    return Request("https://translate.adminforge.de/translate", data=body.encode(), headers=headers)


def _decode(service: str, body: bytes, count: int) -> list[str]:
    name, _ = _PROVIDERS[service]
    try:
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict) or data.get("error"):
            raise ValueError
        if service == "mymemory":
            if data.get("quotaFinished") or str(data.get("responseStatus")) == "429":
                raise RuntimeError(f"{name} {_QUOTA}")
            if str(data["responseStatus"]) != "200":
                raise ValueError
            raw = data["responseData"]["translatedText"]
            if not isinstance(raw, str):
                raise ValueError
            if raw.strip().upper().startswith("MYMEMORY WARNING"):
                raise RuntimeError(f"{name} {_QUOTA}")
            lines = [html.unescape(raw)]
        else:
            lines = data["translatedText"]
        if not isinstance(lines, list) or len(lines) != count:
            raise ValueError
        for line in lines:
            if (not isinstance(line, str) or not line.strip() or len(line) > 4000
                    or _UNSAFE.search(line.strip())):
                raise ValueError
        return [line.strip() for line in lines]
    except (KeyError, TypeError, ValueError, RecursionError):
        raise RuntimeError(f"{name} 未返回有效译文，请稍后重试或手动编辑。") from None


def translate(service: str, texts: list[str], source: str = "zh", target: str = "en") -> list[str]:
    """Accept a fixed provider and bounded segments. Never echo URLs or external errors."""
    if not isinstance(service, str) or service not in _PROVIDERS:
        raise ValueError("请选择可用的联网翻译服务。")
    if not all(isinstance(code, str) and code in _LANGUAGES for code in (source, target)):
        raise ValueError("请选择支持的原文语言和目标语言。")
    if source == target:
        raise ValueError("原文语言与目标语言不能相同。")
    name, limit = _PROVIDERS[service]
    if not isinstance(texts, list) or not 1 <= len(texts) <= limit:
        raise ValueError(f"{name} 每次可翻译 1 至 {limit} 段原文。")
    for text in texts:
        if not isinstance(text, str) or not text.strip() or _UNSAFE.search(text):
            raise ValueError("请提供有效的字幕原文，每段只允许一行。")
        if len(text.encode("utf-8")) > 500:
            raise ValueError("每段原文最多 500 字节，请拆分后再试。")
    request = _request(service, texts, source, target)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=20) as response:
            body = response.read(_MAX_BYTES + 1)
    except HTTPError as exc:
        exc.close()
        if exc.code == 429:
            raise RuntimeError(f"{name} {_QUOTA}") from None
        if exc.code in (400, 422):
            raise RuntimeError(f"{name} 无法翻译这组字幕，请检查原文或改选其他语言、服务。") from None
        raise RuntimeError(f"{name} 暂不可用（HTTP {exc.code}），请稍后再试。") from None
    except (OSError, HTTPException, ValueError):
        raise RuntimeError(f"无法连接 {name}，请检查网络后重试。") from None
    if len(body) > _MAX_BYTES:
        raise RuntimeError(f"{name} 返回数据过大，请稍后重试。")
    return _decode(service, body, len(texts))
