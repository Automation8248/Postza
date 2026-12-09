import os
import json
import random
import requests
import traceback
from urllib.parse import quote
from datetime import datetime, timedelta

# Secrets from Environment Variables
WEBHOOK_URL = os.getenv("FACEBOOK_INTRESTING_FACT_WEBHOOK")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_FAILD_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("FAILED_CHAT_ID")

# Dynamic Paths setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VIDEO_FOLDER = os.path.join(BASE_DIR, "Videos")
TRACK_FILE = os.path.join(BASE_DIR, "track.json")
TITLE_FILE = os.path.join(BASE_DIR, "title.txt")
HASHTAG_FILE = os.path.join(BASE_DIR, "hastag.txt")

COOLING_DAYS = 60
VIDEO_DELETE_DAYS = 7
VALID_VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm'}

def send_telegram_alert(error_message):
    """Failure hone par Telegram thread 8 me alert bhejta hai."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials missing, alert send nahi hua.")
        return

    text = (
        f"🚨 **Automation Failed**\n\n"
        f"**Automation Name:** Facebook Interesting Fact\n"
        f"**Social Media:** Facebook\n"
        f"**Repository:** Postza\n\n"
        f"**Error Details:**\n`{error_message}`"
    )
    
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "message_thread_id": 8,
        "text": text,
        "parse_mode": "Markdown"
    }
    
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"Telegram request failed: {e}")

def load_tracking_data():
    if not os.path.exists(TRACK_FILE):
        return {"titles": {}, "hashtags": {}, "used_videos": {}}
    
    with open(TRACK_FILE, 'r', encoding='utf-8') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            data = {"titles": {}, "hashtags": {}, "used_videos": {}}
            
    now = datetime.now()
    cleaned_data = {
        "titles": {},
        "hashtags": {},
        "used_videos": data.get("used_videos", {})
    }
    
    # Sirf titles aur hashtags ka 60-day cooling clean karein
    for category in ["titles", "hashtags"]:
        if category in data:
            for item, timestamp_str in data[category].items():
                item_date = datetime.fromisoformat(timestamp_str)
                if now - item_date < timedelta(days=COOLING_DAYS):
                    cleaned_data[category][item] = timestamp_str
                    
    return cleaned_data

def save_tracking_data(data):
    with open(TRACK_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_available_items(filepath, cooling_dict):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Missing file: {filepath}")
        
    with open(filepath, 'r', encoding='utf-8') as f:
        items = [line.strip() for line in f.readlines() if line.strip()]
        
    return [item for item in items if item not in cooling_dict]

def get_random_video(used_videos_dict):
    if not os.path.exists(VIDEO_FOLDER):
        raise FileNotFoundError(f"Missing folder: {VIDEO_FOLDER}. Please create it and add videos.")

    files = os.listdir(VIDEO_FOLDER)
    # Sirf valid aur unused videos filter karein
    videos = [
        f for f in files
        if os.path.splitext(f)[1].lower() in VALID_VIDEO_EXTENSIONS
        and f not in used_videos_dict
    ]
    
    if not videos:
        raise ValueError(f"'{VIDEO_FOLDER}' me koi naya (unused) video nahi bacha hai.")
        
    selected_filename = random.choice(videos)
    return selected_filename, os.path.join(VIDEO_FOLDER, selected_filename)

def post_to_webhook(video_filename, title, hashtag):
    if not WEBHOOK_URL:
        raise ValueError("FACEBOOK_INTRESTING_FACT_WEBHOOK environment variable set nahi hai.")

    repo_path = f"Facebook Intresting Fact/Videos/{video_filename}"
    raw_video_url = f"https://raw.githubusercontent.com/Automation8248/Postza/main/{quote(repo_path)}"

    payload = {
        "video_url": raw_video_url,
        "title": title,
        "hashtag": hashtag
    }
    
    response = requests.post(WEBHOOK_URL, json=payload)
    
    if response.status_code not in [200, 204]:
        raise Exception(f"Webhook failed with status {response.status_code}: {response.text}")

def cleanup_old_videos(tracking_data):
    """7 din se purane used videos ko folder aur track.json dono se delete karta hai."""
    now = datetime.now()
    used_videos = tracking_data.get("used_videos", {})
    to_remove = []

    for filename, timestamp_str in used_videos.items():
        used_date = datetime.fromisoformat(timestamp_str)
        if now - used_date >= timedelta(days=VIDEO_DELETE_DAYS):
            video_path = os.path.join(VIDEO_FOLDER, filename)
            if os.path.exists(video_path):
                try:
                    os.remove(video_path)
                    print(f"7+ days old video deleted: {filename}")
                except Exception as e:
                    print(f"Error deleting {filename}: {e}")
                    continue
            to_remove.append(filename)

    for filename in to_remove:
        del tracking_data["used_videos"][filename]

def main():
    try:
        tracking_data = load_tracking_data()
        
        available_titles = get_available_items(TITLE_FILE, tracking_data["titles"])
        available_hashtags = get_available_items(HASHTAG_FILE, tracking_data["hashtags"])
        
        if not available_titles:
            raise ValueError("Koi title nahi bacha (Sab 60-day cooling me hain).")
        if not available_hashtags:
            raise ValueError("Koi hashtag nahi bacha (Sab 60-day cooling me hain).")

        selected_title = random.choice(available_titles)
        selected_hashtag = random.choice(available_hashtags)
        video_filename, selected_video_path = get_random_video(tracking_data["used_videos"])
        
        print(f"Sending JSON to Webhook for video: {video_filename}")
        post_to_webhook(video_filename, selected_title, selected_hashtag)
        
        # Webhook success ke baad current items ko track me add karein
        current_time_str = datetime.now().isoformat()
        tracking_data["titles"][selected_title] = current_time_str
        tracking_data["hashtags"][selected_hashtag] = current_time_str
        tracking_data["used_videos"][video_filename] = current_time_str
        
        # Webhook success ke baad 7 din se purane used videos check aur delete karein
        cleanup_old_videos(tracking_data)
        
        save_tracking_data(tracking_data)
        print(f"Successfully posted aur track.json update ho gaya: {video_filename}")

    except Exception as e:
        error_msg = str(e)
        full_trace = traceback.format_exc()
        print(f"Error aagaya:\n{full_trace}")
        
        send_telegram_alert(error_msg)
        raise e

if __name__ == "__main__":
    main()
