# บอทแจ้งเตือนโพสต์ Facebook เข้า Discord

บอทนี้ตรวจโพสต์ใหม่จากเพจ Facebook ทุก 30 นาที แล้วส่งเข้าช่อง Discord อัตโนมัติ
รันบน **GitHub Actions** จึงไม่ต้องเปิดคอมหรือเช่าเซิร์ฟเวอร์ และใช้งานฟรี

## หลักการทำงาน

```
เพจ Facebook → (แปลงเป็น RSS) → GitHub Actions (check.py) → Discord Webhook → ช่อง Discord
```

1. Facebook ไม่เปิด API ให้ดึงโพสต์เพจคนอื่นได้ง่าย จึงใช้บริการแปลงเพจเป็น **RSS** แทน
2. GitHub Actions รัน `check.py` ตามเวลาที่ตั้งไว้ อ่าน RSS และเทียบกับ `seen.json`
3. โพสต์ไหนยังไม่เคยส่ง จะถูกส่งเข้า Discord ผ่าน Webhook
4. รายการโพสต์ที่ส่งแล้วถูกบันทึกกลับใน `seen.json` เพื่อไม่ให้ส่งซ้ำ

## โครงสร้างไฟล์

```
discord-bot/
├── .github/
│   └── workflows/
│       └── notify.yml     # ตั้งเวลาให้ GitHub รันบอท
├── check.py               # สคริปต์หลัก
├── seen.json              # สร้างอัตโนมัติหลังรันครั้งแรก
├── .gitignore
└── README.md
```

## สิ่งที่ต้องเตรียม

- บัญชี GitHub และ repo (public หรือ private ก็ได้)
- เซิร์ฟเวอร์ Discord ที่คุณมีสิทธิ์ **จัดการเว็บฮุค** (Manage Webhooks)
- ลิงก์ RSS ของเพจ Facebook ที่ต้องการติดตาม

---

## ขั้นตอนที่ 1: สร้าง Discord Webhook

1. คลิกชื่อเซิร์ฟเวอร์มุมซ้ายบน → **การตั้งค่าเซิร์ฟเวอร์**
2. หมวด "แอป" → **การบูรณาการ** (Integrations) → **เว็บฮุค** (Webhooks)
3. กด **เว็บฮุคใหม่** → ตั้งชื่อ → เลือกช่องที่จะให้ข้อความไปลง
4. กด **คัดลอก URL เว็บฮุค** เก็บไว้ก่อน (หน้าตาประมาณ `https://discord.com/api/webhooks/.../...`)

> ⚠️ **อย่าแชร์ URL นี้กับใคร และอย่าโพสต์ในแชทหรือใส่ในโค้ด**
> ใครมี URL ก็ส่งข้อความเข้าช่องคุณได้ หากหลุดไปแล้ว ให้ลบเว็บฮุคนั้นแล้วสร้างใหม่ทันที

## ขั้นตอนที่ 2: หาลิงก์ RSS ของเพจ Facebook

เลือกวิธีใดวิธีหนึ่ง:

| วิธี | ข้อดี | ข้อเสีย |
|---|---|---|
| [rss.app](https://rss.app) | ใช้ง่าย มีหน้าเว็บ | แพ็กเกจฟรีจำกัดจำนวนฟีด |
| [FetchRSS](https://fetchrss.com) | ใช้ง่าย | แพ็กเกจฟรีจำกัด |
| [RSSHub](https://docs.rsshub.app) (self-host) | ฟรี ปรับแต่งได้ | ต้องตั้งเซิร์ฟเวอร์เอง |

ทำตามบริการที่เลือก ใส่ลิงก์เพจ Facebook แล้วคัดลอกลิงก์ RSS ที่ได้มา

> หมายเหตุ: บริการเหล่านี้ดึงได้เฉพาะเพจสาธารณะ และอาจหยุดทำงานหรือดึงไม่ได้เป็นบางช่วง
> เพราะ Facebook เปลี่ยนระบบบ่อย ส่วนโพสต์ในกลุ่ม (Group) และ Messenger ดึงไม่ได้
>
> ถ้าเป็นเพจที่คุณเป็นแอดมินเอง ใช้ Facebook Graph API + Webhooks ทางการได้ ซึ่งเสถียรกว่า

## ขั้นตอนที่ 3: ใส่ไฟล์ลง repo

### `check.py`

```python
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
```

### `.github/workflows/notify.yml`

```yaml
name: fb-to-discord
on:
  schedule:
    - cron: "7,37 * * * *"   # ทุก 30 นาที
  workflow_dispatch:          # กดรันเองได้

permissions:
  contents: write

concurrency:
  group: fb-to-discord

jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref_name }}
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install feedparser requests
      - run: python check.py
        env:
          DISCORD_WEBHOOK_URL: ${{ secrets.DISCORD_WEBHOOK_URL }}
          RSS_URL: ${{ secrets.RSS_URL }}
      - name: บันทึกโพสต์ที่ส่งไปแล้ว
        if: ${{ !cancelled() }}
        run: |
          [ -f seen.json ] || exit 0
          git config user.name "bot"
          git config user.email "bot@users.noreply.github.com"
          git add seen.json
          git diff --staged --quiet || (git commit -m "update seen" && git push)
```

### `.gitignore`

```
.env
__pycache__/
```

**วิธีสร้างไฟล์บนเว็บ GitHub:** เปิด repo → **Add file** → **Create new file**
พิมพ์ชื่อไฟล์ (สำหรับ workflow พิมพ์ `.github/workflows/notify.yml` ได้เลย GitHub จะสร้างโฟลเดอร์ให้เอง)
วางโค้ด แล้วกด **Commit changes**

## ขั้นตอนที่ 4: ตั้งค่า Secrets

ไปที่ repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| ชื่อ | ค่า |
|---|---|
| `DISCORD_WEBHOOK_URL` | URL เว็บฮุคจากขั้นตอนที่ 1 |
| `RSS_URL` | ลิงก์ RSS จากขั้นตอนที่ 2 |

## ขั้นตอนที่ 5: ทดสอบ

1. ไปแท็บ **Actions** ของ repo (ถ้าขึ้นให้กดเปิดใช้งาน Workflows ให้กดอนุญาต)
2. เลือก workflow **fb-to-discord** → กด **Run workflow**
3. รอบแรกบอท **จะไม่ส่งอะไร** แค่จดโพสต์ปัจจุบันลง `seen.json` เพื่อไม่ให้ท่วมช่องด้วยโพสต์เก่า
4. เมื่อเพจมีโพสต์ใหม่ ข้อความจะเข้า Discord ในรอบถัดไป (ประมาณ 30 นาที บางครั้งช้ากว่านั้น)

### ทดสอบว่า Webhook ใช้ได้ (ไม่ต้องรอโพสต์ใหม่)

รันคำสั่งนี้ในเครื่อง ถ้าได้ `204` แปลว่าสำเร็จ และจะมีข้อความขึ้นในช่อง Discord

```python
import requests
r = requests.post("ใส่ URL เว็บฮุค", json={"content": "✅ ทดสอบบอทสำเร็จ"})
print(r.status_code)
```

---

## ปรับแต่ง

- **เปลี่ยนความถี่:** แก้ `cron` ใน `notify.yml` (ต่ำสุด 5 นาที) เช่น `"*/15 * * * *"` = ทุก 15 นาที (ใช้โควตามากขึ้นใน repo ส่วนตัว)
- **ติดตามหลายเพจ:** สร้าง RSS แยกต่อเพจ แล้วเพิ่ม loop ใน `check.py` หรือทำ workflow แยก
- **แก้หน้าตาข้อความ:** แก้ส่วน `embeds` ใน `check.py` (ใส่สี `color` รูป `image` ได้)

## แก้ปัญหาที่พบบ่อย

| อาการ | สาเหตุ / วิธีแก้ |
|---|---|
| รันแล้วไม่ส่งอะไรเลย | ปกติสำหรับรอบแรก รอให้เพจโพสต์ใหม่ หรือทดสอบโดยลบ ID ของโพสต์ล่าสุดออกจาก `seen.json` (ไม่ต้องลบทั้งไฟล์) แล้วกด Run workflow |
| `KeyError: DISCORD_WEBHOOK_URL` | ยังไม่ได้ตั้ง Secrets หรือพิมพ์ชื่อผิด |
| Webhook ตอบ 404 | เว็บฮุคถูกลบไปแล้ว ให้สร้างใหม่และอัปเดต Secret |
| Webhook ตอบ 429 | ส่งถี่เกินไป Discord จำกัดอัตราการส่ง ให้ลดความถี่หรือเพิ่มหน่วงเวลา |
| `git push` ล้มเหลวใน Actions | ตรวจว่า `permissions: contents: write` อยู่ใน workflow และ Settings → Actions → General → Workflow permissions เป็น Read and write |
| `feed.entries` ว่าง | ลิงก์ RSS ผิดหรือบริการแปลง RSS ดึงเพจไม่ได้ ลองเปิดลิงก์ในเบราว์เซอร์ดู |
| บอทหยุดรันเอง | repo ที่ไม่มีกิจกรรมนานราว 60 วัน GitHub จะปิด schedule ให้เข้าแท็บ Actions แล้วเปิดใหม่ |

## ข้อควรรู้

- cron ของ GitHub Actions อาจช้าไปหลายนาทีตามโหลดของ GitHub ไม่เหมาะกับงานที่ต้องเรียลไทม์
- repo สาธารณะจะมองเห็น `seen.json` ได้ แต่ Secrets ไม่หลุด
- repo ส่วนตัวมีโควตา Actions รายเดือน แต่ละรอบคิดอย่างน้อย 1 นาที การรันทุก 30 นาทีใช้ประมาณ 1,500 นาทีต่อเดือนขึ้นไป (GitHub Free ให้ 2,000 นาที)
- การดึงข้อมูล Facebook ด้วยวิธีจำลองล็อกอินหรือ scraping ผิดข้อกำหนดของ Facebook และเสี่ยงโดนแบน ไม่แนะนำ
