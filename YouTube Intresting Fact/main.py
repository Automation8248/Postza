import os
import json
import random
import requests
from datetime import datetime, timedelta
from urllib.parse import quote

# ================= CONFIG =================
AUTOMATION_NAME = "YouTube Intresting Fact Automation"
SOCIAL_MEDIA_NAME = "YouTube"
REPO_NAME = "Postza"
FOLDER_NAME = "YouTube Intresting Fact"

# Public Repo Video Source
GITHUB_OWNER = "Automation8248"
GITHUB_REPO = "Postza"
VIDEO_FOLDER_PATH = "Facebook Intresting Fact/Videos"
BRANCH = "main"

# Files (inside YouTube Intresting Fact folder)
TITLE_FILE = "title.txt"
HASHTAG_FILE = "hastag.txt"
HISTORY_FILE = "history.json"

# Settings
COOLDOWN_DAYS = 30
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv", ".m4v")

# Secrets
WEBHOOK_URL = os.getenv("YT_INTRESTING_FACT_WEBHOOK")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_FAILD_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("FAILED_CHAT_ID")
TELEGRAM_THREAD_ID = 8


def send_telegram_error(error_message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials missing. Error:", error_message)
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    text = (
        f"❌ <b>Automation Failed</b>\n\n"
        f"🤖 <b>Automation Name:</b> {AUTOMATION_NAME}\n"
        f"📱 <b>Social Media:</b> {SOCIAL_MEDIA_NAME}\n"
        f"📦 <b>Repo:</b> {REPO_NAME}\n"
        f"📁 <b>Folder:</b> {FOLDER_NAME}\n"
        f"⚠️ <b>Error:</b> {error_message}"
    )
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "message_thread_id": TELEGRAM_THREAD_ID,
        "text": text,
        "parse_mode": "HTML"
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception as e:
        print("Telegram alert send karne me error:", e)


def load_lines(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File nahi mili: {filepath}")
    with open(filepath, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    if not lines:
        raise ValueError(f"File khali hai: {filepath}")
    return lines


def load_history():
    default_data = {
        "titles": {},
        "hashtags": {},
        "used_videos": {}
    }
    if not os.path.exists(HISTORY_FILE):
        return default_data
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            for key in default_data:
                if key not in data:
                    data[key] = {}
            return data
    except (json.JSONDecodeError, ValueError):
        return default_data


def save_history(data):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def pick_with_cooldown(items, history_dict, item_type):
    now = datetime.utcnow()
    eligible = []

    for item in items:
        last_used_str = history_dict.get(item)
        if not last_used_str:
            eligible.append(item)
        else:
            last_used = datetime.fromisoformat(last_used_str)
            if now - last_used >= timedelta(days=COOLDOWN_DAYS):
                eligible.append(item)

    if not eligible:
        raise RuntimeError(f"Sabhi {item_type} abhi {COOLDOWN_DAYS}-day cooling period me hain.")

    return random.choice(eligible)


def fetch_unused_video(used_videos_dict):
    encoded_path = quote(VIDEO_FOLDER_PATH)
    api_url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/contents/{encoded_path}?ref={BRANCH}"

    headers = {"Accept": "application/vnd.github.v3+json"}
    resp = requests.get(api_url, headers=headers, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"GitHub API error ({resp.status_code}): {resp.text}")

    files = resp.json()
    if not isinstance(files, list):
        raise RuntimeError("GitHub folder response valid list nahi hai.")

    available_videos = []
    for file_info in files:
        if file_info.get("type") != "file":
            continue
        name = file_info.get("name", "")
        if name.lower().endswith(VIDEO_EXTENSIONS):
            if name not in used_videos_dict:
                raw_url = file_info.get("download_url") or (
                    f"https://raw.githubusercontent.com/{GITHUB_OWNER}/{GITHUB_REPO}/"
                    f"{BRANCH}/{encoded_path}/{quote(name)}"
                )
                available_videos.append({"name": name, "url": raw_url})

    if not available_videos:
        raise RuntimeError("Public repo ke Videos folder me koi naya unused video nahi mila.")

    return random.choice(available_videos)


def main():
    try:
        if not WEBHOOK_URL:
            raise ValueError("YT_INTRESTING_FACT_WEBHOOK secret set nahi hai.")

        titles = load_lines(TITLE_FILE)
        hashtags = load_lines(HASHTAG_FILE)
        history = load_history()

        selected_title = pick_with_cooldown(titles, history["titles"], "titles")
        selected_hashtag = pick_with_cooldown(hashtags, history["hashtags"], "hashtags")
        selected_video = fetch_unused_video(history["used_videos"])

        payload = {
            "video_url": selected_video["url"],
            "title": selected_title,
            "hashtag": selected_hashtag
        }

        response = requests.post(WEBHOOK_URL, json=payload, timeout=30)
        if response.status_code not in (200, 201, 202, 204):
            raise RuntimeError(f"Webhook failed ({response.status_code}): {response.text}")

        # Webhook success hone ke baad hi history.json update hoga
        now_iso = datetime.utcnow().isoformat()
        history["titles"][selected_title] = now_iso
        history["hashtags"][selected_hashtag] = now_iso
        history["used_videos"][selected_video["name"]] = {
            "url": selected_video["url"],
            "title": selected_title,
            "hashtag": selected_hashtag,
            "used_at": now_iso
        }
        save_history(history)

        print("Success! Data webhook pe send ho gaya:")
        print(json.dumps(payload, indent=2, ensure_ascii=False))

    except Exception as e:
        error_msg = str(e)
        print("Error:", error_msg)
        send_telegram_error(error_msg)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
