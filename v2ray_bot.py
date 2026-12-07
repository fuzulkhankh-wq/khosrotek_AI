#!/usr/bin/env python3
import html
import os
import random
import time

import requests

GITHUB_USER = os.environ.get("GITHUB_USER", "barry-far")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "V2ray-Config")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")
CONFIG_PATH = os.environ.get("CONFIG_PATH", "Sub1.txt")
SAMPLE_SIZE = int(os.environ.get("SAMPLE_SIZE", "10"))   # چند کانفیگ تصادفی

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
RAW_URL = (
    f"https://raw.githubusercontent.com/"
    f"{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}/{CONFIG_PATH}"
)

PROTOCOLS = {
    "vmess": "🔷 Vmess",
    "vless": "🟢 Vless",
    "trojan": "🔴 Trojan",
    "ss": "🟦 ShadowSocks",
    "hysteria2": "🟪 Hysteria2",
    "hy2": "🟪 Hysteria2",
    "tuic": "🟩 TUIC",
}


def fetch_config():
    r = requests.get(RAW_URL, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"❌ دانلود فایل ناموفق: {r.status_code} از {RAW_URL}")
    return r.text


def parse_configs(text):
    seen, out = set(), []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "://" not in line:
            continue
        proto = line.split("://", 1)[0].lower().strip()
        if line in seen:
            continue
        seen.add(line)
        label = PROTOCOLS.get(proto, f"⚪ {proto.upper()}")
        out.append((label, line))
    return out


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
    for _ in range(5):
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

    all_configs = parse_configs(fetch_config())
    if not all_configs:
        raise SystemExit("❌ هیچ کانفیگی در فایل پیدا نشد")

    picked = random.sample(all_configs, min(SAMPLE_SIZE, len(all_configs)))
    print(f"📦 از {len(all_configs)} کانفیگ، {len(picked)} تا انتخاب شد")

    messages = list(build_messages(picked))
    for i, msg in enumerate(messages, start=1):
        send_message(msg)
        print(f"✅ پیام {i} از {len(messages)} ارسال شد")
        time.sleep(3)

    # پیام معرفی کانال، بعد از کانفیگ‌ها
    send_message(PROMO_TEXT)
    print("📣 پیام معرفی کانال ارسال شد")

    print(f"🎉 {len(picked)} کانفیگ + پیام معرفی ارسال شد")

if __name__ == "__main__":
    main()
