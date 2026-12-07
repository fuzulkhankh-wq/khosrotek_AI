#!/usr/bin/env python3
import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

NEWS_PER_RUN = int(os.environ.get("NEWS_PER_RUN", "5"))
MAX_AGE_HOURS = int(os.environ.get("NEWS_MAX_AGE_HOURS", "14"))

STATE_FILE = "news_state.json"
MAX_SEEN = 1500
TEHRAN = ZoneInfo("Asia/Tehran")

FEEDS = {
    "دیجیاتو": "https://digiato.com/feed",
    "زومیت": "https://www.zoomit.ir/feed/",
    "گجت‌نیوز": "https://gadgetnews.net/feed/",
    "سخت‌افزار": "https://www.sakhtafzarmag.com/feed",
}

PROMO_TEXT = (
    "📣 <b>کانال ما رو به دیگران معرفی کنید</b>\n\n"
    "🚀 <b>Khosrotek</b>\n"
    "💎 مخزن تکنولوژی و کانفیگ‌های رایگان\n"
    "🔗 https://t.me/khosrotek"
)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; KhosrotekNewsBot/1.0)"}
TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def clean(text):
    text = html.unescape(text or "")
    text = TAG_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def parse_date(value):
    try:
        dt = parsedate_to_datetime(value)
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_seen():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return set(json.load(f).get("seen", []))
    except Exception:
        return set()


def save_seen(seen):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"seen": list(seen)[-MAX_SEEN:]}, f, ensure_ascii=False, indent=2)


def fetch_feed(source, url):
    items = []
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as exc:
        print(f"⚠️ {source}: {exc}")
        return items

    for node in root.iter("item"):
        title = clean(node.findtext("title"))
        link = (node.findtext("link") or "").strip()
        if not title or not link:
            continue
        raw_date = (
            node.findtext("pubDate")
            or node.findtext("{http://purl.org/dc/elements/1.1/}date")
            or ""
        )
        items.append(
            {
                "source": source,
                "title": title,
                "link": link,
                "summary": clean(node.findtext("description"))[:220],
                "dt": parse_date(raw_date),
            }
        )
    return items


def format_item(item):
    title = (
        f'<a href="{html.escape(item["link"], quote=True)}">'
        f'{html.escape(item["title"])}</a>'
    )
    parts = [f"📰 <b>{title}</b>"]
    if item["summary"]:
        summary = item["summary"]
        if len(summary) >= 220:
            summary = summary[:217].rstrip() + "..."
        parts.append(f"📝 {html.escape(summary)}")
    meta = f"🏷 {html.escape(item['source'])}"
    if item["dt"]:
        meta += " | 🕒 " + item["dt"].astimezone(TEHRAN).strftime("%H:%M")
    parts.append(meta)
    return "\n\n".join(parts)


def send_message(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    for attempt in range(6):
        try:
            r = requests.post(
                url,
                data={
                    "chat_id": CHAT_ID,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": "true",
                },
                timeout=30,
            )
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            wait = 5 * (attempt + 1)
            print(f"⚠️ قطع ارتباط با تلگرام ({exc.__class__.__name__}) — {wait} ثانیه صبر...")
            time.sleep(wait)
            continue

        if r.status_code == 200:
            return
        if r.status_code == 429:
            wait = r.json().get("parameters", {}).get("retry_after", 5)
            print(f"⏳ محدودیت تلگرام، {wait} ثانیه صبر...")
            time.sleep(wait + 1)
            continue
        raise SystemExit(f"❌ تلگرام خطا داد {r.status_code}: {r.text[:200]}")

    raise SystemExit("❌ ارسال بعد از چند تلاش ناموفق بود")


def main():
    if not TOKEN or not CHAT_ID:
        raise SystemExit("❌ سکرت TELEGRAM_BOT_TOKEN یا TELEGRAM_CHAT_ID خالی است")

    seen = load_seen()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=MAX_AGE_HOURS)

    candidates = {}
    for source, url in FEEDS.items():
        items = fetch_feed(source, url)
        print(f"   • {source}: {len(items)} آیتم")
        for item in items:
            if item["link"] in seen:
                continue
            if item["dt"] and item["dt"] < cutoff:
                continue
            candidates.setdefault(item["link"], item)

    if not candidates:
        print("ℹ️ خبر جدیدی پیدا نشد؛ چیزی ارسال نشد.")
        return

    ordered = sorted(
        candidates.values(),
        key=lambda x: x["dt"] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    picked = ordered[:NEWS_PER_RUN]

    for item in picked:
        send_message(format_item(item))
        seen.add(item["link"])
        print(f"✅ {item['source']}: {item['title'][:60]}")
        time.sleep(2)

    time.sleep(5)
    send_message(PROMO_TEXT)
    print("📣 پیام معرفی کانال ارسال شد")

    save_seen(seen)
    print(f"🎉 {len(picked)} خبر ارسال شد")


if __name__ == "__main__":
    main()
