"""URL + メモから投稿文を生成し、X APIで投稿するStreamlitアプリ。"""

from __future__ import annotations

import os

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from fetcher import fetch_page_info
from generator import generate_tweet
from poster import browser_post_url, post_tweet

load_dotenv(override=True)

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


def run_generate(url: str, note: str) -> None:
    if not url.strip():
        st.error("URLを入力してください。")
        return
    with st.spinner("ページを読み込み、Gemini検索で情報収集中..."):
        try:
            page = fetch_page_info(url.strip())
            st.session_state.page_title = page.title
            st.session_state.draft = generate_tweet(page, note)
            st.success("投稿文を生成しました。内容を確認して投稿してください。")
        except Exception as exc:
            st.error(f"生成に失敗しました: {exc}")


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
    st.caption("メモ入力中に Ctrl+Enter で生成できます")
    submitted = st.form_submit_button("生成する", type="primary", use_container_width=True)

st.session_state.input_url = url
st.session_state.input_note = note

if submitted:
    run_generate(url, note)

components.html(
    """
    <script>
    const doc = window.parent.document;
    const handler = (e) => {
      if (e.ctrlKey && e.key === "Enter") {
        const buttons = doc.querySelectorAll("button");
        for (const btn of buttons) {
          if (btn.innerText.includes("生成する")) {
            btn.click();
            break;
          }
        }
      }
    };
    doc.removeEventListener("keydown", window._tweetPosterCtrlEnter);
    window._tweetPosterCtrlEnter = handler;
    doc.addEventListener("keydown", handler);
    </script>
    """,
    height=0,
)

if st.session_state.page_title:
    st.info(f"取得したページ: {st.session_state.page_title}")

st.text_area(
    "投稿プレビュー（編集できます）",
    key="draft",
    height=200,
)

char_count = len(st.session_state.draft)
col1, col2 = st.columns(2)
with col1:
    st.caption(f"{char_count} / 280 文字")
with col2:
    if char_count > 280:
        st.warning("280文字を超えています")

can_post = bool(st.session_state.draft.strip()) and char_count <= 280

if st.button(
    "Xに投稿する",
    type="primary",
    use_container_width=True,
    disabled=not can_post,
):
    with st.spinner("投稿中..."):
        try:
            tweet_url = post_tweet(st.session_state.draft.strip())
            st.success("投稿しました！")
            st.link_button("投稿を見る", tweet_url)
        except Exception as exc:
            st.error(f"投稿に失敗しました: {exc}")

with st.expander("予備: ブラウザで投稿（API不要）"):
    if can_post:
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
