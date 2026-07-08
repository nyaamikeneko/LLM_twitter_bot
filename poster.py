"""X API v2 で投稿する。"""

from __future__ import annotations

import os
from urllib.parse import quote

import tweepy
from dotenv import load_dotenv

load_dotenv(override=True)


def _missing_keys() -> list[str]:
    required = [
        "X_API_KEY",
        "X_API_SECRET",
        "X_ACCESS_TOKEN",
        "X_ACCESS_TOKEN_SECRET",
    ]
    return [key for key in required if not os.getenv(key)]


def post_tweet(text: str) -> str:
    missing = _missing_keys()
    if missing:
        raise RuntimeError(
            "X API の設定が不足しています。.env に以下を追加してください: "
            + ", ".join(missing)
        )

    if not text.strip():
        raise ValueError("投稿文が空です。")
    if len(text) > 280:
        raise ValueError("投稿文は280文字以内にしてください。")

    client = tweepy.Client(
        consumer_key=os.environ["X_API_KEY"],
        consumer_secret=os.environ["X_API_SECRET"],
        access_token=os.environ["X_ACCESS_TOKEN"],
        access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
    )

    try:
        response = client.create_tweet(text=text)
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
                "キーを再発行して .env を更新したら start.bat でアプリを再起動してください。"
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
    if len(text) > 280:
        raise ValueError("投稿文は280文字以内にしてください。")
    return f"https://x.com/intent/tweet?text={quote(text.strip())}"
