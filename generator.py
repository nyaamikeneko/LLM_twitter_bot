"""LLMで投稿文を生成する（Gemini / Groq 対応）。"""

from __future__ import annotations

import os

import requests
from google import genai
from google.genai import types

from fetcher import PageInfo
from text_utils import trim_to_tweet_length, tweet_length

GEMINI_DEFAULT_MODEL = "gemini-2.5-flash"
GEMINI_FALLBACK_MODELS = ("gemini-2.5-flash-lite",)
GROQ_DEFAULT_MODEL = "llama-3.3-70b-versatile"


def _gemini_search_enabled() -> bool:
    value = os.getenv("GEMINI_USE_SEARCH", "true").strip().lower()
    return value in ("1", "true", "yes", "on")


def _build_prompt(page: PageInfo, user_note: str, use_search: bool) -> str:
    note_section = user_note.strip() or "（特になし）"
    desc_section = page.description or "（ページ概要は取得できませんでした）"
    search_line = (
        "- Google検索を使ってURLの内容や背景情報も調べ、正確な投稿文にしてください。"
        if use_search
        else ""
    )
    return f"""あなたは科学・技術・教育系のリンクを紹介するXアカウントの執筆者です。
知人に「これ見つけた」と送るような、地味で具体的な紹介文を書いてください。

## 文体（以下の例に合わせる）

例1:
統計数理研究所が無料講座をYouTubeで公開しています。
記述統計から推測統計、分布や仮説検定、ブートストラップや並び替え検定など、ベーシックな内容を復習したい方向けです。

例2:
英語で論文を書く際の英文校正をしてくれるChatGPT用のプロンプト例が公開されています

例3:
BBCがggplotを使って記事を書いているそうですが、そのためのRパッケージであるbbplotについての説明です。ニュース記事にも使われるような大衆受けする図を手早く作るのに使えるかもです。

例4:
ハーバード大学のコンピュータサイエンスコース「CS50」の日本語訳が公開されました。動画の日本語字幕、日本語化されたリソース等があります。

例5:
ChatGPTの知見をまとめた東京大学のグループの資料です。ChatGPTのコア技術・関連技術が詳しく解説されています。

## 書き方のルール

- 280文字以内（URLを含む）
- 2文が基本。1文だけ、または2文＋URL改行でもよい
- 1文目: 誰が・何を公開したか（主語＋事実）
- 2文目: 中身の具体名詞（トピック列挙、含まれるもの、誰向けか、使い道のひとこと）
- 語尾は例に合わせる: 〜です / 〜しています / 〜されています / 〜されました / 〜かもです / そうですが
- 推量は控えめに。でしょう・とされていますの連発はしない
- サイト名・サービス名に「」は付けない（コース名など固有の正式名称は可）
- 宣伝・勧誘っぽい表現は禁止（おすすめ、ぜひ、注目、役立つ、チェック、ご紹介 など）
- AIっぽい抽象表現も禁止（多岐にわたる、様々な、充実した、貴重な、知的好奇心 など）
- ハッシュタグ・絵文字なし
- URLは本文の直後に改行して1行（ユーザーが渡したURLをそのまま使う）
- 投稿文のみ出力（説明や前置き不要）
{search_line}

## 入力

URL: {page.url}
ページタイトル: {page.title}
ページ概要: {desc_section}
ユーザーからのメモ: {note_section}
"""


def _trim_tweet(text: str) -> str:
    text = text.strip()
    if not text:
        raise RuntimeError("LLMから投稿文を取得できませんでした。")
    if tweet_length(text) > 280:
        text = trim_to_tweet_length(text)
    return text


def _generate_with_groq(prompt: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY が設定されていません。.env にキーを追加してください。"
        )

    model = os.getenv("GROQ_MODEL", GROQ_DEFAULT_MODEL)
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
        },
        timeout=90,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _generate_with_gemini_model(
    client: genai.Client,
    model_name: str,
    prompt: str,
    use_search: bool,
) -> str:
    tools = [types.Tool(google_search=types.GoogleSearch())] if use_search else None
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(tools=tools),
    )
    return (response.text or "").strip()


def _generate_with_gemini(prompt: str, use_search: bool) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY が設定されていません。.env にキーを追加してください。"
        )

    client = genai.Client(api_key=api_key)
    configured = os.getenv("GEMINI_MODEL", GEMINI_DEFAULT_MODEL)
    models = [configured, *[m for m in GEMINI_FALLBACK_MODELS if m != configured]]

    last_error: Exception | None = None
    for model_name in models:
        try:
            text = _generate_with_gemini_model(client, model_name, prompt, use_search)
            if text:
                return text
            last_error = RuntimeError(f"{model_name} から空の応答が返りました")
        except Exception as exc:
            last_error = exc
            message = str(exc)
            if any(
                marker in message
                for marker in ("429", "RESOURCE_EXHAUSTED", "404", "NOT_FOUND")
            ):
                continue
            raise

    raise RuntimeError(
        "Gemini API で投稿文を生成できませんでした。\n"
        "対処法:\n"
        "1. .env の GEMINI_MODEL を gemini-2.5-flash に設定\n"
        "2. https://aistudio.google.com の Billing / クレジット残高を確認\n"
        f"詳細: {last_error}"
    ) from last_error


def generate_tweet(page: PageInfo, user_note: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    use_search = _gemini_search_enabled() and provider == "gemini"
    prompt = _build_prompt(page, user_note, use_search)

    if provider == "gemini":
        text = _generate_with_gemini(prompt, use_search)
    elif provider == "groq":
        text = _generate_with_groq(prompt)
    else:
        raise RuntimeError(
            f"未対応の LLM_PROVIDER です: {provider}（gemini または groq）"
        )

    return _trim_tweet(text)
