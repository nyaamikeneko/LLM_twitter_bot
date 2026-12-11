# Tweet Poster

URL と短いメモから LLM（Gemini / Groq）で紹介文を生成し、X API で投稿する Streamlit アプリです。
画像の添付と予約投稿（毎日 19:00 JST）にも対応しています。

## 準備

1. Python 3.10 以上をインストール
2. `.env.example` をコピーして `.env` を作り、APIキーを設定
   - `GEMINI_API_KEY`（Groq を使う場合は `LLM_PROVIDER=groq` と `GROQ_API_KEY`）
   - X API の4つのキー（`X_API_KEY` / `X_API_SECRET` / `X_ACCESS_TOKEN` / `X_ACCESS_TOKEN_SECRET`）。App の権限は **Read and Write**

## 起動

### Windows

`start.bat` をダブルクリック（`create_shortcut.bat` でデスクトップにショートカットを作れます）。

### Mac

初回だけターミナルで次を実行します。

```bash
cd llm_twitter_bot
cp .env.example .env
open -e .env        # キーを入力して保存
```

その後は Finder で `start.command` をダブルクリックするだけで起動します
（初回は仮想環境 `.venv` の作成とパッケージのインストールを自動で行います）。

「開発元を確認できないため開けません」と出た場合は、`start.command` を右クリック →「開く」を選ぶか、
ターミナルで `chmod +x start.command` を実行してから再度開いてください。

ターミナルから手動で起動する場合:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## 予約投稿の自動実行

予約投稿は、アプリが起動している間は自動で処理されます。
アプリを閉じていても投稿したい場合は、`run_scheduled.py` を定期実行してください（同時に動いても二重投稿はしません）。

- **Windows**: タスクスケジューラで `scheduled_task.bat` を毎日 19:00 以降（例: 19:05）に実行
- **Mac**: `crontab -e` で次の1行を追加（パスは置いた場所に合わせる。Mac がスリープ中は実行されません）

  ```
  5 19 * * * /Users/あなた/llm_twitter_bot/scheduled_task.sh
  ```

実行結果は `scheduled.log` に記録されます。
