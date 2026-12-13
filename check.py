import html
import json
import os
import re
import sys
import time

import feedparser
import requests

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
RSS_URL = os.environ["RSS_URL"]
SEEN_FILE = "seen.json"


def clean(text):
    """ตัดแท็ก HTML ที่ติดมากับ RSS ออก"""
    text = re.sub(r"<br\s*/?>|</p>", "\n", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def send(entry):
    payload = {"embeds": [{
        "title": clean(entry.get("title", ""))[:256] or "โพสต์ใหม่",
        "description": clean(entry.get("summary", ""))[:500],
        "url": entry.get("link"),
    }]}
    for _ in range(3):
        r = requests.post(WEBHOOK_URL, json=payload, timeout=30)
        if r.status_code != 429:
            break
        time.sleep(float(r.headers.get("Retry-After", 5)))
    if not r.ok:
        # ไม่พิมพ์ URL เว็บฮุคลง log
        raise RuntimeError(f"Discord ตอบ {r.status_code}")


def main():
    try:
        with open(SEEN_FILE) as f:
            seen = set(json.load(f))
        first_run = False
    except FileNotFoundError:
        seen = set()
        first_run = True

    feed = feedparser.parse(RSS_URL)
    if not feed.entries:
        sys.exit("ไม่พบโพสต์ใน RSS: ตรวจลิงก์ RSS_URL หรือบริการแปลง RSS")

    try:
        for entry in reversed(feed.entries):
            uid = entry.get("id") or entry.get("link")
            if not uid or uid in seen:
                continue
            if not first_run:  # รอบแรกแค่จดไว้ ไม่ส่งโพสต์เก่า
                send(entry)
                time.sleep(1)
            seen.add(uid)  # จดหลังส่งสำเร็จเท่านั้น
    finally:
        # ถ้าส่งพลาดกลางทาง ยังบันทึกโพสต์ที่ส่งสำเร็จแล้ว
        if not (first_run and not seen):
            with open(SEEN_FILE, "w") as f:
                json.dump(sorted(seen), f, indent=0)


if __name__ == "__main__":
    main()
