#!/bin/bash
# Mac用起動スクリプト（Finderでダブルクリックで起動）
cd "$(dirname "$0")" || exit 1

echo ""
echo "========================================"
echo "  Tweet Poster"
echo "  http://localhost:8501"
echo "  このウィンドウを閉じるとアプリが停止します"
echo "========================================"
echo ""

if [ ! -f ".env" ]; then
    echo "[ERROR] .env がありません。.env.example をコピーして .env を作り、APIキーを設定してください。"
    read -r -p "Enterキーで閉じます"
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "[ERROR] python3 が見つかりません。Python 3.10 以上をインストールしてください（brew install python など）。"
        read -r -p "Enterキーで閉じます"
        exit 1
    fi
    echo "初回セットアップ中（仮想環境を作成）..."
    python3 -m venv .venv || { read -r -p "仮想環境の作成に失敗しました。Enterキーで閉じます"; exit 1; }
fi

if ! .venv/bin/python -c "import streamlit, tweepy, google.genai, streamlit_paste_button, requests_oauthlib; v = tuple(int(x) for x in streamlit.__version__.split('.')[:2]); assert v >= (1, 45)" >/dev/null 2>&1; then
    echo "必要なパッケージをインストール中..."
    .venv/bin/python -m pip install --upgrade pip >/dev/null
    .venv/bin/python -m pip install --upgrade -r requirements.txt || { read -r -p "インストールに失敗しました。Enterキーで閉じます"; exit 1; }
fi

# 古いプロセスが 8501 番ポートを使っていたら停止
OLD_PID=$(lsof -ti tcp:8501 -sTCP:LISTEN 2>/dev/null)
if [ -n "$OLD_PID" ]; then
    echo "8501番ポートの古いプロセスを停止します..."
    kill $OLD_PID 2>/dev/null
    sleep 1
fi

.venv/bin/python -m streamlit run app.py --server.port 8501 --server.headless false --theme.base light

echo ""
echo "アプリを停止しました。"
