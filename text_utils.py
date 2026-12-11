"""Xの文字数カウント（twitter-text v3 の weighted length 準拠、URLはt.co短縮の23文字換算）。"""

from __future__ import annotations

import re

# X は URL を ASCII 部分までとして扱う（直後の日本語はURLに含めない）
_URL_PATTERN = re.compile(r"https?://[!-~]+")
TCO_URL_LENGTH = 23

# twitter-text v3 config: この範囲は1文字、それ以外（CJK・記号・絵文字など）は2文字
_LIGHT_RANGES = (
    (0x0000, 0x10FF),  # ラテン・ギリシャ・キリル等
    (0x2000, 0x200D),  # 一般句読点の一部
    (0x2010, 0x201F),  # ダッシュ・引用符
    (0x2032, 0x2037),  # プライム
)

# 前の文字と合わせて1つの絵文字になる結合用文字（単独では数えない）
_ZERO_WEIGHT_RANGES = (
    (0xFE00, 0xFE0F),  # 異体字セレクタ
    (0x1F3FB, 0x1F3FF),  # 肌の色
    (0xE0020, 0xE007F),  # タグ文字（地域旗）
)
_ZWJ = "‍"


def _in(code: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(lo <= code <= hi for lo, hi in ranges)


def _char_weight(ch: str) -> int:
    code = ord(ch)
    if _in(code, _ZERO_WEIGHT_RANGES):
        return 0
    return 1 if _in(code, _LIGHT_RANGES) else 2


def _text_weights(text: str) -> list[int]:
    """各文字の重み。ZWJで連結された絵文字は先頭の1文字分だけ数える。"""
    weights: list[int] = []
    joined = False
    for ch in text:
        if ch == _ZWJ:
            weights.append(0)
            joined = True
        elif joined:
            weights.append(0)
            joined = False
        else:
            weights.append(_char_weight(ch))
    return weights


def _segments(text: str) -> list[tuple[str, int]]:
    """テキストを (断片, 重み) に分割する。URLは1断片で23、それ以外は1文字ずつ。"""
    segs: list[tuple[str, int]] = []
    last_end = 0
    for m in _URL_PATTERN.finditer(text):
        chunk = text[last_end : m.start()]
        segs.extend(zip(chunk, _text_weights(chunk)))
        segs.append((m.group(0), TCO_URL_LENGTH))
        last_end = m.end()
    chunk = text[last_end:]
    segs.extend(zip(chunk, _text_weights(chunk)))
    return segs


def tweet_length(text: str) -> int:
    """Xの実際のカウント方式に近い文字数（全角=2、URL=23固定）を返す。"""
    return sum(w for _, w in _segments(text))


def _truncate(text: str, budget: int) -> str:
    """URLを途中で切らずに、budget 以内に収まるところまで残す。"""
    result: list[str] = []
    total = 0
    for seg, w in _segments(text):
        if total + w > budget:
            break
        result.append(seg)
        total += w
    return "".join(result).rstrip()


def trim_to_tweet_length(text: str, limit: int = 280) -> str:
    """weighted length が limit を超える場合、本文末尾を "..." で切り詰める。

    末尾にURLがある場合（生成文の形式）は、URLを残して本文側だけを削る。
    """
    if tweet_length(text) <= limit:
        return text

    ellipsis = "..."
    body, tail = text, ""
    urls = list(_URL_PATTERN.finditer(text))
    if urls and not text[urls[-1].end() :].strip():
        last = urls[-1]
        # URL直前の空白・改行ごと末尾として残す
        body = text[: last.start()].rstrip()
        tail = text[len(body) : last.end()]

    budget = limit - tweet_length(ellipsis) - tweet_length(tail)
    if budget <= 0:
        return _truncate(text, limit - tweet_length(ellipsis)) + ellipsis
    return _truncate(body, budget) + ellipsis + tail
