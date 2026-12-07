#!/usr/bin/env python3
import base64
import html
import os
import random
import re
import time

import requests

GITHUB_USER = os.environ.get("GITHUB_USER", "barry-far")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "V2ray-Config")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")

# خالی = همه‌ی فایل‌های Sub*.txt خودکار پیدا می‌شوند
# برای محدود کردن: CONFIG_FILES="Sub1.txt,Sub2.txt"
CONFIG_FILES = os.environ.get("CONFIG_FILES", "").strip()
SAMPLE_SIZE = int(os.environ.get("SAMPLE_SIZE", "10"))
GH_TOKEN = os.environ.get("GH_TOKEN", "").strip()

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

MAX_MESSAGE_LEN = 3500
MAX_LINES = 40

PROMO_TEXT = (
    "📣 <b>کانال ما رو به دیگران معرفی کنید</b>\n\n"
    "🚀 <b>Khosrotek</b>\n"
    "💎 مخزن تکنولوژی و کانفیگ‌های رایگان\n"
    "🔗 https://t.me/khosrotek"
)

RAW_BASE = (
    f"https://raw.githubusercontent.com/"
    f"{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}/"
)

# اگر گرفتن لیست از API ممکن نشد، از این‌ها استفاده می‌شود
FALLBACK_FILES = [f"Sub{i}.txt" for i in range(1, 20)]

PROTOCOLS = {
    "vmess": "🔷 Vmess",
    "vless": "🟢 Vless",
    "trojan": "🔴 Trojan",
    "ss": "🟦 ShadowSocks",
    "hysteria2": "🟪 Hysteria2",
    "hy2": "🟪 Hysteria2",
    "tuic": "🟩 TUIC",
}

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "khosrotek-bot/1.0"})


def discover_files():
    """همه‌ی فایل‌های Sub*.txt ریپوی مبدأ را پیدا می‌کند."""
    if CONFIG_FILES:
        return [f.strip() for f in CONFIG_FILES.split(",") if f.strip()]

    api = (
        f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}"
        f"/git/trees/{GITHUB_BRANCH}?recursive=1"
    )
    headers = {"Accept": "application/vnd.github+json"}
    if GH_TOKEN:
        headers["Authorization"] = f"Bearer {GH_TOKEN}"

    try:
        r = SESSION.get(api, headers=headers, timeout=30)
        r.raise_for_status()
        paths = [i["path"] for i in r.json().get("tree", []) if i.get("type") == "blob"]
        names = [p for p in paths if re.fullmatch(r"Sub\d+\.txt", p)]
        if names:
            return sorted(names, key=lambda s: int(re.search(r"\d+", s).group()))
    except Exception as exc:
        print(f"⚠️ لیست فایل‌ها از API گرفته نشد ({exc}) — از لیست پیش‌فرض استفاده می‌کنم")

    return FALLBACK_FILES


def fetch_text(name):
    """محتوای یک فایل Sub را می‌خواند (اگر base64 بود، دیکد می‌کند)."""
    r = SESSION.get(RAW_BASE + name, timeout=30)
    if r.status_code != 200:
        print(f"⚠️ {name}: HTTP {r.status_code} — رد شد")
        return ""

    text = r.text
    if "://" not in text:
        try:
            text = base64.b64decode(text).decode("utf-8", "replace")
        except Exception:
            pass
    return text


def parse_configs(text, seen, out):
    """کانفیگ‌ها را از متن استخراج می‌کند و تکراری‌ها را حذف می‌کند."""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "://" not in line:
            continue
        if line in seen:
            continue
        seen.add(line)
        proto = line.split("://", 1)[0].lower().strip()
        label = PROTOCOLS.get(proto, f"⚪ {proto.upper()}")
        out.append((label, line))


def build_messages(configs):
    head = "📋 کانفیگ‌های v2ray\n\n"
    buf, count = head, 0
    for i, (label, cfg) in enumerate(configs, start=1):
        block = f"{i}. {label}\n<code>{html.escape(cfg)}</code>\n\n"
        if count and (len(buf) + len(block) > MAX_MESSAGE_LEN or count >= MAX_LINES):
            yield buf
            buf, count = head, 0
        buf += block
        count += 1
    if count:
        yield buf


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
        raise SystemExit(f"❌ تلگرام خطا داد {r.status_code}: {r.text[:300]}")

    raise SystemExit("❌ ارسال بعد از چند تلاش ناموفق بود")


def main():
    if not TOKEN or not CHAT_ID:
        raise SystemExit("❌ سکرت TELEGRAM_BOT_TOKEN یا TELEGRAM_CHAT_ID خالی است")

    files = discover_files()
    print(f"📚 {len(files)} فایل مبدأ: {', '.join(files)}")

    seen, all_configs = set(), []
    for name in files:
        before = len(all_configs)
        parse_configs(fetch_text(name), seen, all_configs)
        print(f"   • {name}: {len(all_configs) - before} کانفیگ یکتا")

    if not all_configs:
        raise SystemExit("❌ هیچ کانفیگی در فایل‌ها پیدا نشد")

    picked = random.sample(all_configs, min(SAMPLE_SIZE, len(all_configs)))
    print(f"📦 از {len(all_configs)} کانفیگ، {len(picked)} تا تصادفی انتخاب شد")

    messages = list(build_messages(picked))
    for i, msg in enumerate(messages, start=1):
        send_message(msg)
        print(f"✅ پیام {i} از {len(messages)} ارسال شد")
        time.sleep(3)

    send_message(PROMO_TEXT)
    print("📣 پیام معرفی کانال ارسال شد")

    print(f"🎉 {len(picked)} کانفیگ + پیام معرفی ارسال شد")


if __name__ == "__main__":
    main()
