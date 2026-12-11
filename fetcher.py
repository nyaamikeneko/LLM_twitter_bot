"""URLからページのメタデータを取得する。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
}
TIMEOUT = 15


@dataclass
class PageInfo:
    url: str
    title: str
    description: str


def _clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _fallback_page_info(url: str) -> PageInfo:
    host = urlparse(url).netloc or url
    return PageInfo(url=url, title=host, description="")


def fetch_page_info(url: str) -> PageInfo:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("http:// または https:// で始まる有効なURLを入力してください。")

    try:
        response = requests.get(
            url,
            headers=DEFAULT_HEADERS,
            timeout=TIMEOUT,
            allow_redirects=True,
        )
    except requests.RequestException:
        return _fallback_page_info(url)

    if response.status_code >= 400:
        return _fallback_page_info(url)

    # ヘッダーで charset が指定されていない場合だけ推測する
    if "charset" not in response.headers.get("Content-Type", "").lower():
        response.encoding = response.apparent_encoding or "utf-8"

    soup = BeautifulSoup(response.text, "html.parser")

    title = ""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = _clean(og_title["content"])
    elif soup.title and soup.title.string:
        title = _clean(soup.title.string)
    else:
        title = url

    description = ""
    og_desc = soup.find("meta", property="og:description")
    if og_desc and og_desc.get("content"):
        description = _clean(og_desc["content"])
    else:
        meta_desc = soup.find("meta", attrs={"name": re.compile(r"description", re.I)})
        if meta_desc and meta_desc.get("content"):
            description = _clean(meta_desc["content"])

    return PageInfo(url=url, title=title, description=description)
