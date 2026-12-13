# บอทแจ้งเตือนโพสต์เพจ Facebook เข้า Discord

ตรวจโพสต์ใหม่จาก**เพจที่คุณเป็นแอดมิน**ผ่าน Facebook Graph API ทุก 5 นาที แล้วส่งเข้าช่อง Discord
รันบน GitHub Actions ไม่ต้องเปิดคอมหรือเช่าเซิร์ฟเวอร์

```
เพจ Facebook → Graph API → GitHub Actions (check.py) → Discord Webhook
```

> ⚠️ URL เว็บฮุคและ token เป็นความลับ ใส่ใน GitHub Secrets เท่านั้น ห้ามใส่ในไฟล์หรือส่งในแชท

## 1. สร้าง Discord Webhook

ตั้งค่าเซิร์ฟเวอร์ → การบูรณาการ → เว็บฮุค → เว็บฮุคใหม่ → เลือกช่อง → คัดลอก URL

## 2. สร้างแอป Facebook

1. เข้า [developers.facebook.com](https://developers.facebook.com) ด้วยบัญชีที่เป็นแอดมินเพจ แล้วสมัครเป็นนักพัฒนา
2. **My Apps → Create App** เลือก use case เกี่ยวกับการจัดการเพจ (Manage everything on your Page)

ชื่อเมนูของ Meta เปลี่ยนบ่อย อาจไม่ตรงกับที่เขียนไว้ทุกคำ

## 3. ขอ Page access token แบบไม่มีวันหมดอายุตายตัว

1. เปิด [Graph API Explorer](https://developers.facebook.com/tools/explorer/) เลือกแอปของคุณ
2. เพิ่มสิทธิ์ `pages_show_list`, `pages_read_engagement`, `pages_read_user_content`
3. กด **Generate Access Token** แล้วเลือกเพจของคุณ
4. นำ token ไปวางใน [Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/) กด **Debug** แล้วกด **Extend Access Token** จะได้ token อายุประมาณ 60 วัน
5. กลับไป Graph API Explorer วาง token ใหม่ในช่อง Access Token แล้วเรียก `me/accounts`
6. ในผลลัพธ์ของเพจคุณ: `id` คือ `FB_PAGE_ID` และ `access_token` คือ `FB_PAGE_TOKEN`

token ของเพจที่ได้จากขั้นนี้ไม่มีวันหมดอายุตายตัว แต่อาจใช้ไม่ได้ในบางกรณี เช่น เปลี่ยนรหัสผ่านหรือถอนสิทธิ์แอป

## 4. ตั้งค่า Secrets

repo → **Settings → Secrets and variables → Actions → New repository secret**

| ชื่อ | ค่า |
|---|---|
| `DISCORD_WEBHOOK_URL` | URL เว็บฮุค |
| `FB_PAGE_ID` | ID ของเพจ |
| `FB_PAGE_TOKEN` | Page access token |

### ข้อความแจ้งเตือนและการแท็ก

บอทแท็ก `@everyone` เป็นค่าเริ่มต้น ถ้าต้องการแท็กอย่างอื่น ให้เพิ่ม Secret ชื่อ `DISCORD_MENTION`

| ต้องการแท็ก | ค่าที่ใส่ |
|---|---|
| ทุกคน | `@everyone` |
| คนที่ออนไลน์ | `@here` |
| ยศ | `<@&ID ของยศ>` |
| สมาชิกคนเดียว | `<@ID ของผู้ใช้>` |

วิธีคัดลอก ID: เปิด การตั้งค่าผู้ใช้ → ขั้นสูง → โหมดนักพัฒนา แล้วคลิกขวาที่ยศหรือสมาชิก → คัดลอก ID

แก้ข้อความแจ้งเตือนได้ที่ `MESSAGE` ใน `check.py`

## 5. ทดสอบ

แท็บ **Actions → fb-to-discord → Run workflow**

รอบแรกจะ**ไม่ส่งข้อความ** แค่จดโพสต์ปัจจุบันลง `seen.json` จากนั้นลองโพสต์ในเพจ แล้วกด Run workflow อีกครั้ง

## แก้ปัญหา

| อาการ | วิธีแก้ |
|---|---|
| `ยังไม่ได้ตั้ง Secrets` | เพิ่ม Secret ตามชื่อที่แจ้ง |
| Facebook ตอบ code 190 | token ใช้ไม่ได้แล้ว ทำขั้นตอนที่ 3 ใหม่ |
| Facebook ตอบ code 10 หรือ 200 | สิทธิ์ไม่ครบ ตรวจขั้นตอนที่ 3 |
| Discord ตอบ 404 | เว็บฮุคถูกลบ สร้างใหม่แล้วอัปเดต Secret |
| บอทหยุดรันเอง | repo สาธารณะที่ไม่มีกิจกรรม 60 วันจะถูกปิด schedule ให้เปิดใหม่ที่แท็บ Actions |

## ข้อควรรู้

- เวลารันของ GitHub Actions อาจช้ากว่ากำหนด
- repo สาธารณะจะเห็นโค้ดและ `seen.json` ได้ แต่ไม่เห็น Secrets
- เปลี่ยนความถี่ได้ที่ `cron` ใน `.github/workflows/notify.yml`

## ทางเลือก: รันบน Cloudflare Workers (เช็กทุก 1 นาที)

ใช้แทน GitHub Actions ได้ โค้ดอยู่ที่ `cloudflare/worker.js`

1. สมัคร [Cloudflare](https://dash.cloudflare.com/sign-up) แล้วสร้าง Worker แบบ Hello World
2. **Edit code** → ลบของเดิม วางโค้ดจาก `cloudflare/worker.js` → **Deploy**
3. สร้างฐานข้อมูล **D1** แล้วผูกกับ Worker โดยใช้ชื่อ binding `DB`
4. Worker → **Settings → Variables and Secrets** เพิ่ม `DISCORD_WEBHOOK_URL`, `FB_PAGE_ID`, `FB_PAGE_TOKEN` (ชนิด Secret)
5. **Settings → Trigger Events → Cron Triggers** เพิ่ม `* * * * *`
6. เมื่อใช้ได้แล้ว **ปิด workflow บน GitHub** (Actions → fb-to-discord → ··· → Disable workflow) ไม่อย่างนั้นจะส่งซ้ำ
