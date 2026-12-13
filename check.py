import json
import os
import sys
import time

import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
PAGE_TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
# ใครที่จะถูกแท็ก ค่าเริ่มต้นคือ @everyone เปลี่ยนได้ด้วย Secret DISCORD_MENTION
MENTION = os.environ.get("DISCORD_MENTION", "").strip() or "@everyone"
MESSAGE = "📢 เพจมีโพสต์ใหม่!"
API = "https://graph.facebook.com/v26.0"
SEEN_FILE = "seen.json"


def fetch_posts():
    """โพสต์ล่าสุดของเพจ เรียงจากใหม่ไปเก่า"""
    try:
        r = requests.get(
            f"{API}/{PAGE_ID}/posts",
            params={
                "fields": "id,message,created_time,permalink_url,full_picture",
                "limit": 50,
                "access_token": PAGE_TOKEN,
            },
            timeout=30,
        )
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        # ไม่พิมพ์รายละเอียด เพราะอาจมี token ติดอยู่ใน URL
        sys.exit(f"เรียก Facebook ไม่สำเร็จ ({type(e).__name__})")
    if not r.ok:
        err = data.get("error", {})
        sys.exit(f"Facebook ตอบ {r.status_code} (code {err.get('code')}): {err.get('message')}")
    return data.get("data", [])


def big_link(text, url):
    """ทำแคปชั่นเป็นหัวข้อตัวใหญ่ที่เป็นลิงก์สีฟ้า (ทีละบรรทัด)"""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    result = ""
    for line in lines or ["ดูโพสต์"]:
        if "://" in line:  # Discord ไม่ให้มีลิงก์ซ้อนในข้อความลิงก์
            part = line
        else:
            safe = line.replace("[", "［").replace("]", "］")
            part = f"## [{safe}]({url})"
        if len(result) + len(part) + 1 > 4000:  # ขีดจำกัดของ Discord คือ 4096
            break
        result += part + "\n"
    return result.strip()


def send(post):
    embed = {
        "description": big_link(post.get("message", "")[:2000], post.get("permalink_url")),
        "timestamp": post.get("created_time"),
    }
    if post.get("full_picture"):
        embed["image"] = {"url": post["full_picture"]}
    payload = {
        "content": f"{MENTION} {MESSAGE}".strip(),
        "embeds": [embed],
        "allowed_mentions": {"parse": ["everyone", "roles", "users"]},
    }
    for _ in range(3):
        try:
            r = requests.post(WEBHOOK_URL, json=payload, timeout=30)
        except requests.RequestException as e:
            sys.exit(f"ส่งเข้า Discord ไม่สำเร็จ ({type(e).__name__})")
        if r.status_code != 429:
            break
        time.sleep(float(r.headers.get("Retry-After", 5)))
    if not r.ok:
        sys.exit(f"Discord ตอบ {r.status_code}")


def main():
    missing = [name for name, value in (
        ("DISCORD_WEBHOOK_URL", WEBHOOK_URL),
        ("FB_PAGE_ID", PAGE_ID),
        ("FB_PAGE_TOKEN", PAGE_TOKEN),
    ) if not value]
    if missing:
        sys.exit("ยังไม่ได้ตั้ง Secrets: " + ", ".join(missing))

    try:
        with open(SEEN_FILE) as f:
            seen = set(json.load(f))
        first_run = False
    except FileNotFoundError:
        seen = set()
        first_run = True

    posts = fetch_posts()
    if not posts:
        sys.exit("ไม่พบโพสต์: ตรวจ FB_PAGE_ID และสิทธิ์ของ token")

    try:
        for post in reversed(posts):
            if post["id"] in seen:
                continue
            if not first_run:  # รอบแรกแค่จดไว้ ไม่ส่งโพสต์เก่า
                send(post)
                time.sleep(1)
            seen.add(post["id"])  # จดหลังส่งสำเร็จเท่านั้น
    finally:
        # ถ้าส่งพลาดกลางทาง ยังบันทึกโพสต์ที่ส่งสำเร็จแล้ว
        with open(SEEN_FILE, "w") as f:
            json.dump(sorted(seen), f, indent=0)


if __name__ == "__main__":
    main()
