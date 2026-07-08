"""予約投稿の保存と実行。"""

from __future__ import annotations

import json
import threading
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from poster import post_tweet

JST = ZoneInfo("Asia/Tokyo")
SCHEDULE_FILE = Path(__file__).parent / "scheduled.json"
POST_HOUR = 19
POST_MINUTE = 0
_lock = threading.Lock()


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
    SCHEDULE_FILE.write_text(
        json.dumps([asdict(p) for p in posts], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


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
    return scheduled.strftime("%Y/%m/%d 19:00 (JST)")


def add_scheduled_post(text: str, days_later: int) -> ScheduledPost:
    scheduled = compute_schedule_time(days_later)
    post = ScheduledPost(
        id=uuid.uuid4().hex[:12],
        text=text.strip(),
        scheduled_at=scheduled.isoformat(),
    )
    with _lock:
        posts = _load_all()
        posts.append(post)
        _save_all(posts)
    return post


def list_scheduled_posts() -> list[ScheduledPost]:
    with _lock:
        posts = _load_all()
    return sorted(posts, key=lambda p: p.scheduled_at)


def process_due_posts() -> list[ScheduledPost]:
    now = datetime.now(JST)
    updated: list[ScheduledPost] = []

    with _lock:
        posts = _load_all()
        changed = False
        for post in posts:
            if post.status != "pending":
                continue
            scheduled = datetime.fromisoformat(post.scheduled_at)
            if scheduled > now:
                continue
            try:
                post.tweet_url = post_tweet(post.text)
                post.status = "posted"
                post.error = ""
            except Exception as exc:
                post.status = "failed"
                post.error = str(exc)
            changed = True
            updated.append(post)
        if changed:
            _save_all(posts)

    return updated


def start_background_scheduler(interval_seconds: int = 60) -> None:
    def _loop() -> None:
        while True:
            try:
                process_due_posts()
            except Exception:
                pass
            threading.Event().wait(interval_seconds)

    thread = threading.Thread(target=_loop, daemon=True, name="tweet-scheduler")
    thread.start()
