#!/usr/bin/env python3
import requests
import os
import base64
import time
from zoneinfo import ZoneInfo

TEHRAN = ZoneInfo("Asia/Tehran")

# === تنظیمات repo (باید اینجا تغییر دهید) ===
GITHUB_USER = "your-github-username"  # یوزرنیم خود شما در GitHub
GITHUB_REPO = "your-repo-name"        # اسم ریپازیتوری خودتان
CONFIG_PATH = "Sub1.txt"              # مسیر فایل داخل repo
# ===========================================

GITHUB_API = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents/{CONFIG_PATH}"

def parse_v2ray_config(text):
    """
    پارسر کانفیگ‌هايه v2ray/vmess/vless/trojan/ss/hysteria2
    """
    protocols = {
        "vmess": "🔷 Vmess",
        "vless": "🟢 Vless", 
        "trojan": "🔴 Trojan",
        "ss": "🟦 ShadowSocks",
        "hysteria2": "🟪 Hysteria2",
    }
    
    results = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        if "://" in line:
            protocol_part, uri_part = line.split("://", 1)
            protocol = protocol_part.lower().strip()
            proto_name = protocols.get(protocol, f"⚪ {protocol.upper()}")
            results.append(f"{proto_name}: {uri_part}")
    
    return results

def send_message_to_telegram(token, chat_id, text, parse_mode="Markdown"):
    """رسال پیام تک‌تکه به تلگرام"""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode}
    requests.post(url, data=data)
    time.sleep(0.5)  # تاخیر ۰.۵ ثانیه

def fetch_config():
    """فایل را از GitHub می‌گیرد"""
    headers = {"User-Agent": "MausBot/1.0"}
    r = requests.get(GITHUB_API, headers=headers)
    if r.status_code != 200:
        return None
    file_data = r.json()
    content = base64.b64decode(file_data["content"]).decode("utf-8", errors="replace")
    return content

def main():
    text = fetch_config()
    
    if text:
        configs = parse_v2ray_config(text)
        
        token = «redacted 14 chars»("TELEGRAM_BOT_TOKEN")
        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        
        if configs:
            for i, config in enumerate(configs):
                message = f"📋 کانفیگ {i+1} از `{GITHUB_USER}/{GITHUB_REPO}`:\n`{config}`"
                if token and chat_id:
                    send_message_to_telegram(token, chat_id, message)
                else:
                    print(message)
        else:
            print("❌ فرمت کانفیگ تشخیص داده نشد")
    else:
        print("❌ فایل دریافت نشد")

if __name__ == "__main__":
    main()
