"""予約投稿の保存と実行。"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from poster import post_tweet

JST = ZoneInfo("Asia/Tokyo")
SCHEDULE_FILE = Path(__file__).parent / "scheduled.json"
LOCK_FILE = SCHEDULE_FILE.with_suffix(".lock")
LOCK_STALE_SECONDS = 300
POST_HOUR = 19
POST_MINUTE = 0
_thread_lock = threading.Lock()
_scheduler_started = False


@contextmanager
def _lock():
    """スレッド間＋プロセス間（アプリと run_scheduled.py）の排他ロック。"""
    with _thread_lock:
        deadline = time.monotonic() + 30
        while True:
            try:
                fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                break
            except FileExistsError:
                try:
                    if time.time() - LOCK_FILE.stat().st_mtime > LOCK_STALE_SECONDS:
                        LOCK_FILE.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > deadline:
                    raise TimeoutError("予約データのロックを取得できませんでした。")
                time.sleep(0.2)
        try:
            yield
        finally:
            LOCK_FILE.unlink(missing_ok=True)


@dataclass
class ScheduledPost:
    id: str
    text: str
    scheduled_at: str
    status: str = "pending"
    tweet_url: str = ""
    error: str = ""


def _load_all() -> list[ScheduledPost]:
    if not SCHEDULE_FILE.exists():
        return []
    raw = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
    return [ScheduledPost(**item) for item in raw]


def _save_all(posts: list[ScheduledPost]) -> None:
    tmp = SCHEDULE_FILE.with_suffix(".tmp")
    tmp.write_text(
        json.dumps([asdict(p) for p in posts], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, SCHEDULE_FILE)


def compute_schedule_time(days_later: int) -> datetime:
    target_date = datetime.now(JST).date() + timedelta(days=days_later)
    return datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        POST_HOUR,
        POST_MINUTE,
        tzinfo=JST,
    )


def format_schedule_label(days_later: int) -> str:
    scheduled = compute_schedule_time(days_later)
    return scheduled.strftime("%Y/%m/%d %H:%M (JST)")


def add_scheduled_post(text: str, days_later: int) -> ScheduledPost:
    scheduled = compute_schedule_time(days_later)
    post = ScheduledPost(
        id=uuid.uuid4().hex[:12],
        text=text.strip(),
        scheduled_at=scheduled.isoformat(),
    )
    with _lock():
        posts = _load_all()
        posts.append(post)
        _save_all(posts)
    return post


def list_scheduled_posts() -> list[ScheduledPost]:
    with _lock():
        posts = _load_all()
    return sorted(posts, key=lambda p: p.scheduled_at)


def cancel_scheduled_post(post_id: str) -> bool:
    """未投稿の予約を削除する。"""
    with _lock():
        posts = _load_all()
        kept = [p for p in posts if not (p.id == post_id and p.status == "pending")]
        if len(kept) == len(posts):
            return False
        _save_all(kept)
    return True


def process_due_posts() -> list[ScheduledPost]:
    """期限が来た予約を投稿する。

    先に status を "posting" にして保存してから投稿するので、
    アプリと run_scheduled.py が同時に動いても二重投稿しない。
    """
    now = datetime.now(JST)
    with _lock():
        posts = _load_all()
        claimed = [
            p
            for p in posts
            if p.status == "pending" and datetime.fromisoformat(p.scheduled_at) <= now
        ]
        if not claimed:
            return []
        for post in claimed:
            post.status = "posting"
        _save_all(posts)

    for post in claimed:
        try:
            post.tweet_url = post_tweet(post.text)
            post.status = "posted"
            post.error = ""
        except Exception as exc:
            post.status = "failed"
            post.error = str(exc)

    results = {p.id: p for p in claimed}
    with _lock():
        posts = _load_all()
        posts = [results.get(p.id, p) for p in posts]
        _save_all(posts)
    return claimed


def start_background_scheduler(interval_seconds: int = 60) -> None:
    """アプリ起動中、定期的に予約投稿をチェックする（プロセス内で1回だけ起動）。"""
    global _scheduler_started
    with _thread_lock:
        if _scheduler_started:
            return
        _scheduler_started = True

    def _loop() -> None:
        while True:
            try:
                process_due_posts()
            except Exception as exc:
                print(f"[scheduler] {exc}")
            time.sleep(interval_seconds)

    thread = threading.Thread(target=_loop, daemon=True, name="tweet-scheduler")
    thread.start()
