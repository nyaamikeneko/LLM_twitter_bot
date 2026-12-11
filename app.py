"""URL + メモから投稿文を生成し、X APIで投稿するStreamlitアプリ。"""

from __future__ import annotations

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

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #FFFFFF 0%, #F0FDFA 100%);
    }
    h1, h2, h3 {
        color: #0F766E !important;
    }
    div[data-testid="stMarkdownContainer"] p,
    label, .stCaption {
        color: #134E4A;
    }
    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea {
        border: 1px solid #99F6E4 !important;
        background-color: #FFFFFF !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Tweet Poster")
st.caption("気に入ったサイトを、LLMで丁寧な文面にしてXに投稿")

_provider = os.getenv("LLM_PROVIDER", "gemini")
_model = (
    os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if _provider == "gemini"
    else os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
)
_search_on = os.getenv("GEMINI_USE_SEARCH", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
_search_label = "ON" if _provider == "gemini" and _search_on else "OFF"
st.caption(f"LLM: {_provider} / {_model} / Gemini検索: {_search_label}")

if "draft" not in st.session_state:
    st.session_state.draft = ""
if "page_title" not in st.session_state:
    st.session_state.page_title = ""
if "input_url" not in st.session_state:
    st.session_state.input_url = ""
if "input_note" not in st.session_state:
    st.session_state.input_note = ""
if "last_tweet_url" not in st.session_state:
    st.session_state.last_tweet_url = ""
if "image_bytes" not in st.session_state:
    st.session_state.image_bytes = None
if "image_name" not in st.session_state:
    st.session_state.image_name = ""
if "image_widget_version" not in st.session_state:
    st.session_state.image_widget_version = 0
if "post_error" not in st.session_state:
    st.session_state.post_error = ""
if "schedule_message" not in st.session_state:
    st.session_state.schedule_message = ""


def run_generate(url: str, note: str) -> None:
    st.session_state.last_tweet_url = ""
    if not url.strip():
        st.error("URLを入力してください。")
        return
    spinner = (
        "ページを読み込み、Gemini検索で情報収集中..."
        if _search_label == "ON"
        else "ページを読み込み、投稿文を生成中..."
    )
    with st.spinner(spinner):
        try:
            page = fetch_page_info(url.strip())
            st.session_state.page_title = page.title
            st.session_state.draft = generate_tweet(page, note)
            st.success("投稿文を生成しました。内容を確認して投稿してください。")
        except Exception as exc:
            st.error(f"生成に失敗しました: {exc}")


def _clear_success() -> None:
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


def _on_post() -> None:
    st.session_state.post_error = ""
    st.session_state.schedule_message = ""
    try:
        tweet_url = post_tweet(
            st.session_state.draft.strip(),
            image=st.session_state.image_bytes,
            image_filename=st.session_state.image_name or "image.png",
        )
    except Exception as exc:
        st.session_state.post_error = f"投稿に失敗しました: {exc}"
        return
    st.session_state.last_tweet_url = tweet_url
    _reset_inputs()


def _on_schedule(days_later: int) -> None:
    st.session_state.post_error = ""
    st.session_state.last_tweet_url = ""
    try:
        post = add_scheduled_post(st.session_state.draft, days_later)
    except Exception as exc:
        st.session_state.post_error = f"予約に失敗しました: {exc}"
        return
    st.session_state.schedule_message = (
        f"{format_schedule_label(days_later)} に予約しました（ID: {post.id}）"
    )
    _reset_inputs()


def _on_remove_image() -> None:
    st.session_state.image_bytes = None
    st.session_state.image_name = ""
    st.session_state.image_widget_version += 1


with st.form("input_form", clear_on_submit=False):
    url = st.text_input(
        "URL",
        placeholder="https://example.com/article",
        value=st.session_state.input_url,
    )
    note = st.text_area(
        "短いメモ（任意）",
        placeholder="なぜ気に入ったか、どんな記事か…",
        height=100,
        value=st.session_state.input_note,
    )
    st.caption("メモ入力中に Ctrl+Enter（Macは ⌘+Enter）で生成できます")
    submitted = st.form_submit_button("生成する", type="primary", use_container_width=True)

st.session_state.input_url = url
st.session_state.input_note = note

if submitted:
    run_generate(url, note)

if st.session_state.page_title:
    st.info(f"取得したページ: {st.session_state.page_title}")

st.caption("URLを入力せず、ここに直接文章を入力して投稿することもできます。")
st.text_area(
    "投稿プレビュー（編集できます）",
    key="draft",
    height=200,
    on_change=_clear_success,
)

char_count = tweet_length(st.session_state.draft)
col1, col2 = st.columns(2)
with col1:
    st.caption(f"{char_count} / 280 文字（全角は2文字換算）")
with col2:
    if char_count > 280:
        st.warning("280文字を超えています")

st.markdown("**画像を添付（任意）**")
_img_key = st.session_state.image_widget_version
paste_col, upload_col = st.columns(2)
with paste_col:
    paste_result = paste_image_button(
        "📋 クリップボードから貼り付け",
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
    st.image(st.session_state.image_bytes, caption=st.session_state.image_name, width=200)
    st.button("画像を削除", on_click=_on_remove_image)

can_post = (
    bool(st.session_state.draft.strip()) or bool(st.session_state.image_bytes)
) and char_count <= 280

if st.session_state.last_tweet_url:
    st.success("投稿しました！続けて別のリンクを追加できます。")
    st.link_button("投稿を見る", st.session_state.last_tweet_url, use_container_width=True)

if st.session_state.schedule_message:
    st.success(st.session_state.schedule_message)
if st.session_state.post_error:
    st.error(st.session_state.post_error)

st.button(
    "Xに投稿する",
    type="primary",
    use_container_width=True,
    disabled=not can_post,
    on_click=_on_post,
)

with st.expander("予約投稿（毎日19:00 JST・テキストのみ）"):
    _today_slot = compute_schedule_time(0)
    _first_day = 0 if datetime.now(_today_slot.tzinfo) < _today_slot else 1
    _day_options = list(range(_first_day, 8))
    days_later = st.selectbox(
        "投稿日",
        _day_options,
        format_func=lambda d: ("今日" if d == 0 else f"{d}日後") + f"（{format_schedule_label(d)}）",
    )
    if st.session_state.image_bytes:
        st.caption("※予約投稿には画像は添付されません。")
    st.caption(
        "予約時刻にこのアプリが起動していれば自動で投稿されます。"
        "アプリを閉じていても投稿したい場合は README の「予約投稿の自動実行」を参照してください。"
    )
    st.button(
        "この文面を予約する",
        use_container_width=True,
        disabled=not (st.session_state.draft.strip() and char_count <= 280),
        on_click=_on_schedule,
        args=(days_later,),
    )

    _status_label = {
        "pending": "予約中",
        "posting": "投稿処理中",
        "posted": "投稿済み",
        "failed": "失敗",
    }
    _posts = list_scheduled_posts()
    if _posts:
        st.markdown("**予約一覧**")
    for _post in reversed(_posts[-20:]):
        _when = _post.scheduled_at[:16].replace("T", " ")
        with st.container(border=True):
            st.caption(f"{_when} JST ・ {_status_label.get(_post.status, _post.status)}")
            st.text(_post.text)
            if _post.tweet_url:
                st.markdown(f"[投稿を見る]({_post.tweet_url})")
            if _post.error:
                st.caption(f"エラー: {_post.error}")
            if _post.status == "pending":
                st.button(
                    "予約を取り消す",
                    key=f"cancel_{_post.id}",
                    on_click=cancel_scheduled_post,
                    args=(_post.id,),
                )

with st.expander("予備: ブラウザで投稿（API不要）"):
    if st.session_state.image_bytes:
        st.caption("※画像はブラウザ投稿には反映されません（テキストのみ）。")
    if can_post and st.session_state.draft.strip():
        st.link_button(
            "ブラウザで投稿画面を開く",
            browser_post_url(st.session_state.draft),
            use_container_width=True,
        )
    else:
        st.caption("文面を生成してから使えます。")

with st.expander("API設定"):
    st.markdown(
        """
### X API（401 が出る場合）
1. https://console.x.com/ の **Pay-per-use / Production** App からキーを再発行
2. **Read and Write** 権限を設定してから Access Token を Regenerate
3. `.env` の4つをすべて差し替え:
   - `X_API_KEY` / `X_API_SECRET`
   - `X_ACCESS_TOKEN` / `X_ACCESS_TOKEN_SECRET`

### Gemini検索
- `GEMINI_USE_SEARCH=true`（デフォルトON）
- オフ: `GEMINI_USE_SEARCH=false`
        """
    )
