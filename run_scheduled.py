"""予約投稿の期限が来たものを投稿する（単体実行用）。"""

from __future__ import annotations

from dotenv import load_dotenv

load_dotenv()

from scheduler import process_due_posts


def main() -> None:
    results = process_due_posts()
    if not results:
        print("投稿対象なし")
        return
    for post in results:
        if post.status == "posted":
            print(f"投稿成功: {post.tweet_url}")
        else:
            print(f"投稿失敗: {post.error}")


if __name__ == "__main__":
    main()
