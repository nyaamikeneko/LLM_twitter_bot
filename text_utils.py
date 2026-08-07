"""Xの文字数カウント（全角文字は2文字換算、URLはt.co短縮の23文字換算）。"""

from __future__ import annotations

import re

_URL_PATTERN = re.compile(r"https?://\S+")
TCO_URL_LENGTH = 23

# Xの weighted length 判定で「2文字」扱いになる主な全角レンジ
# (twitter-text の config.json に基づく簡易版)
_WEIGHTED_RANGES = (
    (0x1100, 0x115F),  # ハングル字母
    (0x2E80, 0x303E),  # CJK部首・記号
    (0x3041, 0x33FF),  # ひらがな・カタカナ・CJK互換
    (0x3400, 0x4DBF),  # CJK拡張A
    (0x4E00, 0x9FFF),  # CJK統合漢字
    (0xA000, 0xA4CF),  # 彝文字
    (0xAC00, 0xD7A3),  # ハングル音節
    (0xF900, 0xFAFF),  # CJK互換漢字
    (0xFE30, 0xFE4F),  # CJK互換形
    (0xFF00, 0xFF60),  # 全角英数・記号
    (0xFFE0, 0xFFE6),  # 全角記号
    (0x1F300, 0x1F64F),  # 絵文字系
    (0x1F900, 0x1F9FF),  # 絵文字系
    (0x20000, 0x3FFFD),  # CJK拡張B以降
)


def _char_weight(ch: str) -> int:
    code = ord(ch)
    for lo, hi in _WEIGHTED_RANGES:
        if lo <= code <= hi:
            return 2
    return 1


def tweet_length(text: str) -> int:
    """Xの実際のカウント方式に近い文字数（全角=2、URL=23固定）を返す。"""
    total = 0
    last_end = 0
    for m in _URL_PATTERN.finditer(text):
        total += sum(_char_weight(c) for c in text[last_end : m.start()])
        total += TCO_URL_LENGTH
        last_end = m.end()
    total += sum(_char_weight(c) for c in text[last_end:])
    return total


def trim_to_tweet_length(text: str, limit: int = 280) -> str:
    """weighted length が limit を超える場合、末尾を "..." で切り詰める。"""
    if tweet_length(text) <= limit:
        return text

    ellipsis = "..."
    budget = limit - tweet_length(ellipsis)
    result: list[str] = []
    total = 0
    for ch in text:
        w = _char_weight(ch)
        if total + w > budget:
            break
        result.append(ch)
        total += w
    return "".join(result) + ellipsis
