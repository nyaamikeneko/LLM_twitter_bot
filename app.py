"""URL + メモから投稿文を生成し、X APIで投稿するStreamlitアプリ。"""

from __future__ import annotations

import html
import io
import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from streamlit_paste_button import paste_image_button

from fetcher import fetch_page_info
from generator import generate_tweet
from poster import browser_post_url, post_tweet
from scheduler import (
    add_scheduled_post,
    cancel_scheduled_post,
    compute_schedule_time,
    format_schedule_label,
    list_scheduled_posts,
    start_background_scheduler,
)
from text_utils import tweet_length

load_dotenv(override=True)
start_background_scheduler()

st.set_page_config(page_title="Tweet Poster", page_icon="🐦", layout="centered")

MAX_LEN = 280
ACCENT = "#1D9BF0"

# ---------------------------------------------------------------------------
# スタイル
# OS のダークモードや Streamlit の設定に左右されないよう、色はすべて明示する。
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
:root {
    --tp-bg: #F4F6F9;
    --tp-card: #FFFFFF;
    --tp-text: #0F1419;
    --tp-sub: #536471;
    --tp-border: #CFD9DE;
    --tp-border-strong: #8B98A5;
    --tp-accent: #1D9BF0;
    --tp-accent-dark: #1A8CD8;
    --tp-accent-soft: #E8F5FD;
    --tp-danger: #E0245E;
}

/* ---- 全体 ---- */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: var(--tp-bg) !important;
    color: var(--tp-text) !important;
}
[data-testid="stHeader"] { background: transparent !important; }
.block-container { padding-top: 2.2rem !important; padding-bottom: 4rem !important; max-width: 760px !important; }

.stApp p, .stApp li, .stApp span, .stApp label, .stApp div,
.stApp h1, .stApp h2, .stApp h3, .stApp h4 {
    color: var(--tp-text);
}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * ,
.stApp small { color: var(--tp-sub) !important; }

/* ---- カード（key="card_..." を付けた枠付きコンテナ） ---- */
[class*="st-key-card"] {
    background: var(--tp-card) !important;
    border: 1px solid var(--tp-border) !important;
    border-radius: 16px !important;
    box-shadow: 0 1px 3px rgba(15, 20, 25, 0.06);
    padding: 1.15rem 1.3rem 1.3rem !important;
}
[class*="st-key-card"] [class*="st-key-card"] {
    background: #FBFCFD !important;
    box-shadow: none;
    padding: 0.8rem 1rem !important;
    border-radius: 12px !important;
}

/* ---- ラベル ---- */
[data-testid="stWidgetLabel"] p {
    color: var(--tp-text) !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
}

/* ---- 入力欄 ---- */
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="base-input"],
[data-baseweb="select"] > div {
    background: #FFFFFF !important;
    border-color: var(--tp-border-strong) !important;
    border-radius: 10px !important;
}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div,
[data-testid="stTextInput"] div:has(> input), [data-testid="stTextArea"] div:has(> textarea),
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
    border: 1.5px solid var(--tp-border-strong) !important;
    border-radius: 10px !important;
    background: #FFFFFF !important;
}
[data-baseweb="input"]:focus-within, [data-baseweb="textarea"]:focus-within,
[data-baseweb="select"] > div:focus-within,
[data-testid="stTextInput"] div:has(> input):focus-within,
[data-testid="stTextArea"] div:has(> textarea):focus-within {
    border-color: var(--tp-accent) !important;
    box-shadow: 0 0 0 3px rgba(29, 155, 240, 0.2) !important;
}
.stApp input, .stApp textarea {
    color: var(--tp-text) !important;
    -webkit-text-fill-color: var(--tp-text) !important;
    background: #FFFFFF !important;
    caret-color: var(--tp-accent) !important;
    font-size: 1rem !important;
}
.stApp input::placeholder, .stApp textarea::placeholder {
    color: #8B98A5 !important;
    -webkit-text-fill-color: #8B98A5 !important;
    opacity: 1 !important;
}
[data-baseweb="select"] * { color: var(--tp-text) !important; }
[data-baseweb="popover"] li, [data-baseweb="menu"] li {
    color: var(--tp-text) !important;
    background: #FFFFFF !important;
}
[data-baseweb="popover"] li:hover, [data-baseweb="menu"] li:hover { background: var(--tp-accent-soft) !important; }
[data-testid="InputInstructions"] { display: none !important; }

/* ---- ボタン ---- */
.stButton > button, .stFormSubmitButton > button, .stLinkButton > a,
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {
    min-height: 2.75rem !important;
    border-radius: 999px !important;
    font-weight: 700 !important;
    transition: background-color .15s, border-color .15s, box-shadow .15s !important;
}
/* 副ボタン: 白地＋濃い枠で、押せる範囲がはっきり見えるように */
.stButton > button[kind="secondary"], .stFormSubmitButton > button[kind="secondaryFormSubmit"],
.stLinkButton > a, [data-testid="stBaseButton-secondary"] {
    background: #FFFFFF !important;
    color: var(--tp-text) !important;
    border: 1.5px solid var(--tp-border-strong) !important;
}
.stButton > button[kind="secondary"]:hover, .stLinkButton > a:hover,
[data-testid="stBaseButton-secondary"]:hover {
    background: #EFF3F4 !important;
    border-color: var(--tp-text) !important;
    color: var(--tp-text) !important;
}
.stButton > button[kind="secondary"] *, .stLinkButton > a * { color: var(--tp-text) !important; }
/* 主ボタン: 塗りつぶし */
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"],
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
    background: var(--tp-accent) !important;
    border: 1.5px solid var(--tp-accent) !important;
    color: #FFFFFF !important;
    box-shadow: 0 2px 6px rgba(29, 155, 240, 0.35) !important;
}
.stButton > button[kind="primary"] *, .stFormSubmitButton > button[kind="primaryFormSubmit"] * {
    color: #FFFFFF !important;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {
    background: var(--tp-accent-dark) !important;
    border-color: var(--tp-accent-dark) !important;
}
/* 押せない状態はグレーで明確に */
.stButton > button:disabled, .stFormSubmitButton > button:disabled {
    background: #E1E8ED !important;
    border: 1.5px dashed #AAB8C2 !important;
    color: #657786 !important;
    box-shadow: none !important;
    cursor: not-allowed !important;
}
.stButton > button:disabled * { color: #657786 !important; }
/* 危険操作（取り消し・削除） */
.stApp [class*="st-key-cancel_"] .stButton > button, .stApp .st-key-remove_image .stButton > button {
    color: var(--tp-danger) !important;
    border-color: #F08DAA !important;
}
.stApp [class*="st-key-cancel_"] .stButton > button *, .stApp .st-key-remove_image .stButton > button * {
    color: var(--tp-danger) !important;
}
.stApp [class*="st-key-cancel_"] .stButton > button:hover, .stApp .st-key-remove_image .stButton > button:hover {
    background: #FDECF1 !important;
    border-color: var(--tp-danger) !important;
}
.stApp button p { font-weight: 700 !important; }

/* ---- フォーム（枠を消してカードに馴染ませる） ---- */
[data-testid="stForm"] { border: none !important; padding: 0 !important; background: transparent !important; }

/* ---- ファイルアップロード ---- */
[data-testid="stFileUploaderDropzone"] {
    background: #F7F9FA !important;
    border: 2px dashed var(--tp-border-strong) !important;
    border-radius: 12px !important;
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--tp-accent) !important; background: var(--tp-accent-soft) !important; }
[data-testid="stFileUploaderDropzone"] *, [data-testid="stFileUploaderFile"] * { color: var(--tp-text) !important; }
[data-testid="stFileUploaderDropzone"] small { color: var(--tp-sub) !important; }
[data-testid="stFileUploaderDropzone"] button {
    background: #FFFFFF !important;
    border: 1.5px solid var(--tp-border-strong) !important;
    color: var(--tp-text) !important;
    border-radius: 999px !important;
}

/* ---- タブ ---- */
[data-baseweb="tab-list"] { gap: 0.25rem; border-bottom: 1.5px solid var(--tp-border) !important; }
[data-baseweb="tab"] { padding: 0.5rem 0.9rem !important; border-radius: 8px 8px 0 0 !important; }
[data-baseweb="tab"] p { color: var(--tp-sub) !important; font-weight: 600 !important; }
[data-baseweb="tab"][aria-selected="true"] p { color: var(--tp-accent) !important; }
[data-baseweb="tab"]:hover { background: #F2F6F9 !important; }
[data-baseweb="tab-highlight"] { background: var(--tp-accent) !important; height: 3px !important; }
[data-baseweb="tab-border"] { display: none !important; }

/* ---- エキスパンダー ---- */
[data-testid="stExpander"] details {
    background: var(--tp-card) !important;
    border: 1px solid var(--tp-border) !important;
    border-radius: 14px !important;
}
[data-testid="stExpander"] summary { padding: 0.85rem 1rem !important; }
[data-testid="stExpander"] summary:hover { background: #F7F9FA !important; border-radius: 14px; }
[data-testid="stExpander"] summary p { font-weight: 700 !important; color: var(--tp-text) !important; }
[data-testid="stExpander"] svg { fill: var(--tp-sub) !important; color: var(--tp-sub) !important; }

/* ---- 通知 ---- */
[data-testid="stAlert"] { border-radius: 12px !important; }
[data-testid="stAlertContentSuccess"] * { color: #0B5D32 !important; }
[data-testid="stAlertContentError"] * { color: #9B1C31 !important; }
[data-testid="stAlertContentWarning"] * { color: #7A4B00 !important; }
[data-testid="stAlertContentInfo"] * { color: #0B4A75 !important; }

/* ---- コード・リンク ---- */
.stApp a { color: var(--tp-accent-dark); }
.stApp code { color: #0F1419 !important; background: #EFF3F4 !important; }

/* ---- 独自パーツ ---- */
.tp-hero { display: flex; align-items: center; gap: 0.9rem; margin-bottom: 0.4rem; }
.tp-logo {
    width: 52px; height: 52px; border-radius: 14px; flex-shrink: 0;
    background: var(--tp-accent); color: #FFFFFF !important;
    display: flex; align-items: center; justify-content: center; font-size: 1.7rem;
    box-shadow: 0 4px 12px rgba(29, 155, 240, 0.35);
}
.tp-title { font-size: 1.75rem; font-weight: 800; line-height: 1.2; color: var(--tp-text) !important; margin: 0; }
.tp-tagline { font-size: 0.95rem; color: var(--tp-sub) !important; margin: 0.15rem 0 0; }
.tp-chips { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.6rem 0 1.4rem; }
.tp-chip {
    display: inline-flex; align-items: center; gap: 0.35rem;
    font-size: 0.8rem; font-weight: 600; padding: 0.25rem 0.7rem; border-radius: 999px;
    background: #FFFFFF; border: 1px solid var(--tp-border); color: var(--tp-text) !important;
}
.tp-chip .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.tp-step { display: flex; align-items: center; gap: 0.6rem; margin: 0 0 0.2rem; }
.tp-step-num {
    width: 28px; height: 28px; border-radius: 50%; flex-shrink: 0;
    background: var(--tp-accent); color: #FFFFFF !important;
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 0.9rem;
}
.tp-step-title { font-size: 1.1rem; font-weight: 800; color: var(--tp-text) !important; }
.tp-step-desc { font-size: 0.86rem; color: var(--tp-sub) !important; margin: 0 0 0.6rem 2.35rem; }
.tp-meter { margin: 0.1rem 0 0.2rem; }
.tp-meter-bar { height: 6px; border-radius: 999px; background: #E1E8ED; overflow: hidden; }
.tp-meter-fill { height: 100%; border-radius: 999px; }
.tp-meter-text { display: flex; justify-content: space-between; font-size: 0.82rem; margin-top: 0.3rem; }
.tp-meter-text span { color: var(--tp-sub) !important; }
.tp-meter-text b { font-variant-numeric: tabular-nums; }
.tp-source {
    display: flex; gap: 0.5rem; align-items: center;
    background: var(--tp-accent-soft); border: 1px solid #B9DFF8; border-radius: 10px;
    padding: 0.55rem 0.8rem; font-size: 0.88rem; margin: 0.6rem 0 0.2rem;
}
.tp-source, .tp-source * { color: #0B4A75 !important; }
.tp-status { font-size: 0.78rem; font-weight: 700; padding: 0.15rem 0.6rem; border-radius: 999px; }
.tp-post-text {
    white-space: pre-wrap; word-break: break-word; font-size: 0.92rem; line-height: 1.55;
    background: #F7F9FA; border: 1px solid #E1E8ED; border-radius: 10px; padding: 0.6rem 0.8rem;
    color: var(--tp-text) !important; margin: 0.4rem 0;
}
.tp-hint { font-size: 0.82rem; color: var(--tp-sub) !important; margin-top: 0.15rem; }
.tp-hint kbd {
    font-family: inherit; font-size: 0.75rem; padding: 0.05rem 0.4rem; border-radius: 5px;
    background: #FFFFFF; border: 1px solid var(--tp-border-strong); color: var(--tp-text) !important;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 状態
# ---------------------------------------------------------------------------
_DEFAULTS = {
    "draft": "",
    "page_title": "",
    "input_url": "",
    "input_note": "",
    "last_tweet_url": "",
    "image_bytes": None,
    "image_name": "",
    "image_widget_version": 0,
    "post_error": "",
    "schedule_message": "",
    "generate_message": "",
    "generate_error": "",
}
for _k, _v in _DEFAULTS.items():
    st.session_state.setdefault(_k, _v)

_provider = os.getenv("LLM_PROVIDER", "gemini")
_model = (
    os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if _provider == "gemini"
    else os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
)
_search_on = _provider == "gemini" and os.getenv("GEMINI_USE_SEARCH", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
_x_ready = all(
    os.getenv(k) for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET")
)


# ---------------------------------------------------------------------------
# 表示用ヘルパー
# ---------------------------------------------------------------------------
def _chip(label: str, ok: bool | None = None) -> str:
    color = {True: "#00BA7C", False: "#F4212E", None: ACCENT}[ok]
    return f'<span class="tp-chip"><span class="dot" style="background:{color}"></span>{html.escape(label)}</span>'


def _step(num: int, title: str, desc: str = "") -> None:
    desc_html = f'<p class="tp-step-desc">{html.escape(desc)}</p>' if desc else ""
    st.markdown(
        f'<div class="tp-step"><div class="tp-step-num">{num}</div>'
        f'<div class="tp-step-title">{html.escape(title)}</div></div>{desc_html}',
        unsafe_allow_html=True,
    )


def _meter(count: int) -> None:
    ratio = min(count / MAX_LEN, 1.0)
    if count > MAX_LEN:
        color, msg = "#F4212E", f"{count - MAX_LEN} 文字オーバー"
    elif count > MAX_LEN * 0.9:
        color, msg = "#FFAD1F", f"残り {MAX_LEN - count} 文字"
    else:
        color, msg = ACCENT, f"残り {MAX_LEN - count} 文字"
    st.markdown(
        f"""
<div class="tp-meter">
  <div class="tp-meter-bar"><div class="tp-meter-fill" style="width:{ratio * 100:.1f}%;background:{color}"></div></div>
  <div class="tp-meter-text">
    <span>全角は2文字・URLは23文字として数えます</span>
    <b style="color:{color} !important">{count} / {MAX_LEN}　{msg}</b>
  </div>
</div>""",
        unsafe_allow_html=True,
    )


_STATUS = {
    "pending": ("予約中", "#E8F5FD", "#0B4A75"),
    "posting": ("投稿処理中", "#FFF4DE", "#7A4B00"),
    "posted": ("投稿済み", "#E3F7EE", "#0B5D32"),
    "failed": ("失敗", "#FDECF1", "#9B1C31"),
}


# ---------------------------------------------------------------------------
# コールバック
# ---------------------------------------------------------------------------
def _clear_messages() -> None:
    st.session_state.last_tweet_url = ""
    st.session_state.post_error = ""
    st.session_state.schedule_message = ""


def _reset_inputs() -> None:
    # ウィジェットのキーを書き換えるので、必ずコールバック（描画前）から呼ぶ
    st.session_state.draft = ""
    st.session_state.page_title = ""
    st.session_state.input_url = ""
    st.session_state.input_note = ""
    st.session_state.image_bytes = None
    st.session_state.image_name = ""
    st.session_state.image_widget_version += 1
    st.session_state.generate_message = ""
    st.session_state.generate_error = ""


def _on_generate() -> None:
    _clear_messages()
    st.session_state.generate_message = ""
    st.session_state.generate_error = ""
    url = st.session_state.input_url.strip()
    if not url:
        st.session_state.generate_error = "URLを入力してください。"
        return
    try:
        page = fetch_page_info(url)
        st.session_state.page_title = page.title
        st.session_state.draft = generate_tweet(page, st.session_state.input_note)
        st.session_state.generate_message = "投稿文を生成しました。内容を確認・編集してから投稿してください。"
    except Exception as exc:
        st.session_state.generate_error = f"生成に失敗しました: {exc}"


def _on_post() -> None:
    _clear_messages()
    try:
        tweet_url = post_tweet(
            st.session_state.draft.strip(),
            image=st.session_state.image_bytes,
            image_filename=st.session_state.image_name or "image.png",
        )
    except Exception as exc:
        st.session_state.post_error = f"投稿に失敗しました: {exc}"
        return
    _reset_inputs()
    st.session_state.last_tweet_url = tweet_url


def _on_schedule(days_later: int) -> None:
    _clear_messages()
    try:
        post = add_scheduled_post(st.session_state.draft, days_later)
    except Exception as exc:
        st.session_state.post_error = f"予約に失敗しました: {exc}"
        return
    _reset_inputs()
    st.session_state.schedule_message = (
        f"{format_schedule_label(days_later)} に予約しました（ID: {post.id}）"
    )


def _on_remove_image() -> None:
    st.session_state.image_bytes = None
    st.session_state.image_name = ""
    st.session_state.image_widget_version += 1


def _on_clear_draft() -> None:
    _reset_inputs()
    _clear_messages()


# ---------------------------------------------------------------------------
# ヘッダー
# ---------------------------------------------------------------------------
st.markdown(
    f"""
<div class="tp-hero">
  <div class="tp-logo">🐦</div>
  <div>
    <div class="tp-title">Tweet Poster</div>
    <div class="tp-tagline">気に入ったサイトを、LLMで丁寧な文面にしてXに投稿</div>
  </div>
</div>
<div class="tp-chips">
  {_chip(f"LLM: {_provider} / {_model}")}
  {_chip("Web検索 ON" if _search_on else "Web検索 OFF", True if _search_on else None)}
  {_chip("X API 接続設定あり" if _x_ready else "X API キー未設定", _x_ready)}
</div>
""",
    unsafe_allow_html=True,
)

# 完了メッセージは一番上に出して、見落とさないようにする
if st.session_state.last_tweet_url:
    with st.container(border=True, key="card_1"):
        st.success("投稿しました！続けて次のリンクを入力できます。")
        st.link_button("↗ 投稿を X で見る", st.session_state.last_tweet_url, use_container_width=True)
if st.session_state.schedule_message:
    st.success(st.session_state.schedule_message)

# ---------------------------------------------------------------------------
# ① 素材
# ---------------------------------------------------------------------------
with st.container(border=True, key="card_2"):
    _step(1, "紹介したいページ", "URL と一言メモから、LLM が投稿文の下書きを作ります。")
    with st.form("input_form", clear_on_submit=False, border=False):
        st.text_input("URL", key="input_url", placeholder="https://example.com/article")
        st.text_area(
            "ひとことメモ（任意）",
            key="input_note",
            placeholder="なぜ気に入ったか、どんな記事か…",
            height=96,
        )
        st.markdown(
            '<p class="tp-hint">メモ入力中に <kbd>⌘</kbd> + <kbd>Enter</kbd>（Windows は <kbd>Ctrl</kbd> + <kbd>Enter</kbd>）でも生成できます</p>',
            unsafe_allow_html=True,
        )
        submitted = st.form_submit_button(
            "✨ 投稿文を生成する",
            type="primary",
            use_container_width=True,
        )
    if submitted:
        with st.spinner(
            "ページを読み込み、Web検索で情報収集中…" if _search_on else "ページを読み込み、投稿文を生成中…"
        ):
            _on_generate()
    if st.session_state.generate_error:
        st.error(st.session_state.generate_error)
    if st.session_state.generate_message:
        st.success(st.session_state.generate_message)
    if st.session_state.page_title:
        st.markdown(
            f'<div class="tp-source">📄 <span>取得したページ：<b>{html.escape(st.session_state.page_title)}</b></span></div>',
            unsafe_allow_html=True,
        )

# ---------------------------------------------------------------------------
# ② 投稿文
# ---------------------------------------------------------------------------
with st.container(border=True, key="card_3"):
    _step(2, "投稿文", "生成された文面を自由に編集できます。URL を使わず、ここに直接書いて投稿しても OK。")
    st.text_area(
        "投稿文",
        key="draft",
        height=200,
        on_change=_clear_messages,
        placeholder="ここに投稿する文章が入ります",
        label_visibility="collapsed",
    )
    char_count = tweet_length(st.session_state.draft)
    _meter(char_count)
    if st.session_state.draft or st.session_state.input_url or st.session_state.image_bytes:
        st.button("入力をすべてクリア", key="clear_all", on_click=_on_clear_draft)

# ---------------------------------------------------------------------------
# ③ 画像
# ---------------------------------------------------------------------------
with st.container(border=True, key="card_4"):
    _step(3, "画像（任意）", "クリップボードから貼り付けるか、ファイルを選んでください。今すぐ投稿のときだけ添付されます。")
    _img_key = st.session_state.image_widget_version
    paste_col, upload_col = st.columns([1, 1.6], vertical_alignment="center")
    with paste_col:
        paste_result = paste_image_button(
            "📋 クリップボードから貼り付け",
            text_color="#FFFFFF",
            background_color=ACCENT,
            hover_background_color="#1A8CD8",
            key=f"image_paste_{_img_key}",
            errors="ignore",
        )
        if paste_result.image_data is not None:
            buf = io.BytesIO()
            paste_result.image_data.save(buf, format="PNG")
            pasted = buf.getvalue()
            # 再実行のたびに同じ貼り付け結果で上書きしないよう、変化したときだけ反映
            if st.session_state.get("_last_paste_sig") != hash(pasted):
                st.session_state._last_paste_sig = hash(pasted)
                st.session_state.image_bytes = pasted
                st.session_state.image_name = "pasted_image.png"
    with upload_col:
        uploaded_image = st.file_uploader(
            "画像ファイルを選択",
            type=["png", "jpg", "jpeg", "gif", "webp"],
            key=f"image_uploader_{_img_key}",
            label_visibility="collapsed",
        )
        if (
            uploaded_image is not None
            and st.session_state.get("_last_upload_id") != uploaded_image.file_id
        ):
            st.session_state._last_upload_id = uploaded_image.file_id
            st.session_state.image_bytes = uploaded_image.getvalue()
            st.session_state.image_name = uploaded_image.name

    if st.session_state.image_bytes:
        img_col, info_col = st.columns([1, 2], vertical_alignment="center")
        with img_col:
            st.image(st.session_state.image_bytes, width=180)
        with info_col:
            st.markdown(f"**添付中：** {html.escape(st.session_state.image_name)}")
            st.button("🗑 画像を外す", key="remove_image", on_click=_on_remove_image)

# ---------------------------------------------------------------------------
# ④ 投稿
# ---------------------------------------------------------------------------
has_text = bool(st.session_state.draft.strip())
within_limit = char_count <= MAX_LEN
can_post = (has_text or bool(st.session_state.image_bytes)) and within_limit

with st.container(border=True, key="card_5"):
    _step(4, "投稿する")
    if st.session_state.post_error:
        st.error(st.session_state.post_error)

    tab_now, tab_schedule, tab_browser = st.tabs(["今すぐ投稿", "予約投稿（19:00）", "ブラウザで投稿"])

    with tab_now:
        if not within_limit:
            st.warning(f"{MAX_LEN} 文字を超えているため投稿できません。②で文面を短くしてください。")
        elif not can_post:
            st.caption("②に投稿文を入力するか、③で画像を添付すると投稿できます。")
        elif not _x_ready:
            st.warning("X API のキーが .env に設定されていません。下の「設定のヘルプ」を確認してください。")
        st.button(
            "X に投稿する",
            type="primary",
            use_container_width=True,
            disabled=not can_post,
            on_click=_on_post,
        )

    with tab_schedule:
        _today_slot = compute_schedule_time(0)
        _first_day = 0 if datetime.now(_today_slot.tzinfo) < _today_slot else 1
        days_later = st.selectbox(
            "投稿日",
            list(range(_first_day, 8)),
            format_func=lambda d: ("今日" if d == 0 else f"{d}日後")
            + f"　{format_schedule_label(d)}",
        )
        if st.session_state.image_bytes:
            st.caption("⚠ 予約投稿には画像は添付されません（テキストのみ）。")
        st.button(
            "この文面を予約する",
            type="primary",
            use_container_width=True,
            disabled=not (has_text and within_limit),
            on_click=_on_schedule,
            args=(days_later,),
        )
        st.caption(
            "予約時刻にこのアプリが起動していれば自動で投稿されます。"
            "閉じていても投稿したい場合は README の「予約投稿の自動実行」を参照してください。"
        )

    with tab_browser:
        st.caption("API を使わず、X の投稿画面を文面入りで開きます（テキストのみ）。")
        if has_text and within_limit:
            st.link_button(
                "↗ ブラウザで投稿画面を開く",
                browser_post_url(st.session_state.draft),
                use_container_width=True,
            )
        else:
            st.button("↗ ブラウザで投稿画面を開く", disabled=True, use_container_width=True, key="browser_disabled")

# ---------------------------------------------------------------------------
# 予約一覧
# ---------------------------------------------------------------------------
_posts = list_scheduled_posts()
_pending = sum(1 for p in _posts if p.status == "pending")
with st.expander(f"🗓 予約一覧（予約中 {_pending} 件）", expanded=_pending > 0):
    if not _posts:
        st.caption("予約はまだありません。")
    for _post in reversed(_posts[-20:]):
        _when = _post.scheduled_at[:16].replace("T", " ")
        _label, _bg, _fg = _STATUS.get(_post.status, (_post.status, "#EFF3F4", "#0F1419"))
        with st.container(border=True, key=f"card_post_{_post.id}"):
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:center">'
                f'<b>{html.escape(_when)} JST</b>'
                f'<span class="tp-status" style="background:{_bg};color:{_fg} !important">{_label}</span></div>'
                f'<div class="tp-post-text">{html.escape(_post.text)}</div>',
                unsafe_allow_html=True,
            )
            if _post.error:
                st.error(f"エラー: {_post.error}")
            if _post.tweet_url:
                st.link_button("↗ 投稿を見る", _post.tweet_url)
            if _post.status == "pending":
                st.button(
                    "予約を取り消す",
                    key=f"cancel_{_post.id}",
                    on_click=cancel_scheduled_post,
                    args=(_post.id,),
                )

with st.expander("⚙ 設定のヘルプ"):
    st.markdown(
        """
**X API（401 が出る場合）**

1. https://console.x.com/ の **Pay-per-use / Production** App からキーを再発行
2. **Read and Write** 権限を設定してから Access Token を Regenerate
3. `.env` の4つをすべて差し替え：`X_API_KEY` / `X_API_SECRET` / `X_ACCESS_TOKEN` / `X_ACCESS_TOKEN_SECRET`

**Gemini 検索**

- `GEMINI_USE_SEARCH=true`（デフォルト ON）／ オフにするなら `GEMINI_USE_SEARCH=false`

`.env` を書き換えたらアプリを再起動してください。
        """
    )
