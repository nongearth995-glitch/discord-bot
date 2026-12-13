import os, json
import requests
import feedparser

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
RSS_URL = os.environ["RSS_URL"]
SEEN_FILE = "seen.json"

try:
    with open(SEEN_FILE) as f:
        seen = set(json.load(f))
    first_run = False
except FileNotFoundError:
    seen = set()
    first_run = True

feed = feedparser.parse(RSS_URL)
for entry in reversed(feed.entries):
    uid = entry.get("id") or entry.link
    if uid in seen:
        continue
    seen.add(uid)
    if first_run:
        continue
    requests.post(WEBHOOK_URL, json={"embeds": [{
        "title": entry.title[:256],
        "description": entry.get("summary", "")[:500],
        "url": entry.link,
    }]})

with open(SEEN_FILE, "w") as f:
    json.dump(sorted(seen), f)
