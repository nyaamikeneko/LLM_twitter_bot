"""X API v2 で投稿する。"""

from __future__ import annotations

import io
import os
from urllib.parse import quote

import requests
import tweepy
from dotenv import load_dotenv
from requests_oauthlib import OAuth1

from text_utils import tweet_length

load_dotenv(override=True)


def _missing_keys() -> list[str]:
    required = [
        "X_API_KEY",
        "X_API_SECRET",
        "X_ACCESS_TOKEN",
        "X_ACCESS_TOKEN_SECRET",
    ]
    return [key for key in required if not os.getenv(key)]


def _build_v1_api() -> tweepy.API:
    auth = tweepy.OAuth1UserHandler(
        os.environ["X_API_KEY"],
        os.environ["X_API_SECRET"],
        os.environ["X_ACCESS_TOKEN"],
        os.environ["X_ACCESS_TOKEN_SECRET"],
    )
    return tweepy.API(auth)


MEDIA_UPLOAD_V2_URL = "https://api.x.com/2/media/upload"


def _oauth1() -> OAuth1:
    return OAuth1(
        os.environ["X_API_KEY"],
        os.environ["X_API_SECRET"],
        os.environ["X_ACCESS_TOKEN"],
        os.environ["X_ACCESS_TOKEN_SECRET"],
    )


def _media_category(filename: str) -> str:
    return "tweet_gif" if filename.lower().endswith(".gif") else "tweet_image"


def _upload_media_v2(image: bytes, filename: str) -> str:
    """X API v2 の media upload（v1.1 は廃止予定のためこちらを優先）。"""
    response = requests.post(
        MEDIA_UPLOAD_V2_URL,
        auth=_oauth1(),
        files={"media": (filename, image)},
        data={"media_category": _media_category(filename)},
        timeout=60,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"v2 media upload {response.status_code}: {response.text[:300]}")
    data = response.json().get("data") or {}
    media_id = data.get("id") or data.get("media_id_string")
    if not media_id:
        raise RuntimeError(f"v2 media upload: media id がありません: {response.text[:300]}")
    return str(media_id)


def _upload_media_v1(image: bytes, filename: str) -> str:
    media = _build_v1_api().media_upload(filename=filename, file=io.BytesIO(image))
    return str(media.media_id)


def upload_media(image: bytes, filename: str) -> str:
    """v2 で失敗したら v1.1 で再試行する。"""
    try:
        return _upload_media_v2(image, filename)
    except Exception as v2_exc:
        try:
            return _upload_media_v1(image, filename)
        except Exception as v1_exc:
            raise RuntimeError(
                f"画像のアップロードに失敗しました: v2: {v2_exc} / v1.1: {v1_exc}"
            ) from v1_exc


def post_tweet(
    text: str,
    image: bytes | None = None,
    image_filename: str = "image.png",
) -> str:
    missing = _missing_keys()
    if missing:
        raise RuntimeError(
            "X API の設定が不足しています。.env に以下を追加してください: "
            + ", ".join(missing)
        )

    if not text.strip() and not image:
        raise ValueError("投稿文または画像が必要です。")
    if text.strip() and tweet_length(text) > 280:
        raise ValueError("投稿文は280文字以内にしてください。")

    client = tweepy.Client(
        consumer_key=os.environ["X_API_KEY"],
        consumer_secret=os.environ["X_API_SECRET"],
        access_token=os.environ["X_ACCESS_TOKEN"],
        access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
    )

    media_ids = None
    if image:
        media_ids = [upload_media(image, image_filename)]

    try:
        response = client.create_tweet(text=text or None, media_ids=media_ids)
    except tweepy.TweepyException as exc:
        detail = ""
        response = getattr(exc, "response", None)
        if response is not None and getattr(response, "text", None):
            detail = f" 詳細: {response.text[:300]}"
        message = str(exc)
        if "401" in message:
            raise RuntimeError(
                "X API の認証に失敗しました（401）。console.x.com で "
                "Read and Write 権限を設定し、4つのキーを再発行して .env を更新し、"
                "アプリを再起動してください。"
                + detail
            ) from exc
        if "403" in message:
            raise RuntimeError(
                "X API が拒否しました（403）。console.x.com で "
                "Credits 残高・Project 内の App・Read and Write 権限を確認し、"
                "キーを再発行して .env を更新したらアプリを再起動してください。"
                + detail
            ) from exc
        if "402" in message or "CreditsDepleted" in message:
            raise RuntimeError(
                "X API の Credits が不足しています。console.x.com → Billing で残高を確認してください。"
            ) from exc
        raise

    tweet_id = response.data["id"]
    return f"https://x.com/i/web/status/{tweet_id}"


def browser_post_url(text: str) -> str:
    """API が使えないときの予備手段。"""
    if not text.strip():
        raise ValueError("投稿文が空です。")
    if tweet_length(text) > 280:
        raise ValueError("投稿文は280文字以内にしてください。")
    return f"https://x.com/intent/tweet?text={quote(text.strip())}"
