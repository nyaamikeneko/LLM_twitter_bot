#!/bin/bash
# 予約投稿を1回チェックして投稿する（cron / launchd から定期実行する用）
cd "$(dirname "$0")" || exit 1
PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"
"$PY" run_scheduled.py >> scheduled.log 2>&1
