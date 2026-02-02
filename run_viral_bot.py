import json
import time
import os
import glob
import logging
import requests
from datetime import datetime

from modules.upload_drive import upload_video_to_drive, update_sheet_drive_link
# IMPORT MODULES VỪA TÁCH
from modules.video_handler import get_channel_videos, download_tiktok_video

# IMPORT MODULES CŨ
try:
    from services.sheet_api import (
        get_data_from_sheet, get_last_row_index, update_tiktok_info,
        save_audio_link_to_sheet, save_title_audio_to_sheet
    )
    from services.tts_api import generate_voice, check_request_status
    from modules.video_remix import create_video_from_source_video
    from modules.ai_studio_uploader import run_ai_studio_uploader
except ImportError as e:
    print(f"⚠️ [CRITICAL ERROR] Thiếu module con: {e}")

logging.getLogger('streamlit').setLevel(logging.ERROR)
FOLDER_ID = "1VgkkbUJ82kxzWXJH8cfn7UFMMFBKQkzS"
# --- CẤU HÌNH PATH ---
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(PROJECT_ROOT, "user_settings.json")
CHANNELS_FILE = os.path.join(PROJECT_ROOT, "config", "channels_tracking.json")
TEMP_VOICE_DIR = os.path.join(PROJECT_ROOT, "assets", "temp_voice")
TEMP_VIDEO_DIR = os.path.join(PROJECT_ROOT, "assets", "temp_downloads")

# --- FUNCTIONS ĐIỀU KHIỂN ---
def load_config():
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        return (data.get("sheet_url"), data.get("api_key"), data.get("voice_id"))

SHEET_URL, API_KEY, VOICE_ID = load_config()

def load_channels_tracking():
    with open(CHANNELS_FILE, "r", encoding="utf-8") as f: return json.load(f)

def update_channel_last_video(target_channel_url, new_video_url):
    channels = load_channels_tracking()
    target_input_url = target_channel_url.strip().rstrip("/")
    for ch in channels:
        if ch.get("channel_url", "").strip().rstrip("/") == target_input_url:
            ch["last_video_url"] = new_video_url
    with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
        json.dump(channels, f, indent=4, ensure_ascii=False)

def handle_tts_process(text, voice_id, prefix, row_idx):
    if not text: return None, None
    req_id = generate_voice(API_KEY, text, voice_id, 1.1, 1.0)
    if req_id:
        for _ in range(60):
            time.sleep(2)
            res = check_request_status(API_KEY, req_id)
            if res and res.get("audio_link"):
                path = os.path.join(TEMP_VOICE_DIR, f"{prefix}_{row_idx}.mp3")
                with open(path, 'wb') as f: f.write(requests.get(res["audio_link"]).content)
                return res["audio_link"], path
    return None, None

def process_viral_row(row_idx, local_video_path, current_channel_link):
    print(f"⚙️ [PROCESS] Xử lý dòng: {row_idx}")
    data = get_data_from_sheet(SHEET_URL, row_idx)
    if not data: return False

    # Lấy nội dung script từ Sheet
    # data[0]=URL, data[1]=Title, data[2]=Script
    script_intro = data[1]
    script_content = data[2]

    # --- 1. Tạo TTS (Giọng nói) ---
    t_link, t_path = handle_tts_process(script_intro or "Video", VOICE_ID, "title", row_idx)
    c_link, c_path = handle_tts_process(script_content, VOICE_ID, "content", row_idx)

    # Lưu link audio vào sheet (tuỳ chọn)
    if t_link: save_title_audio_to_sheet(SHEET_URL, row_idx, t_link)
    if c_link: save_audio_link_to_sheet(SHEET_URL, row_idx, c_link)

    try:
        # --- 2. Render Video (Gắn chữ, ghép nhạc) ---
        # Lưu ý: Sửa lại tham số content_text để truyền đúng nội dung
        final_video_path = create_video_from_source_video(
            # Audio & Video nền
            audio_url=c_path or c_link,
            source_video_url=local_video_path,
            title_audio_url=t_path or t_link,

            # Nội dung Text hiển thị
            title_tiktok=script_intro,
            content_text=script_intro,

            # Config
            target_channel_url=current_channel_link,
            output_filename=f"viral_{row_idx}.mp4",
            script_url=SHEET_URL,
            row_index=row_idx
        )

        # --- 3. Upload lên Drive & Cập nhật Sheet ---
        if final_video_path and os.path.exists(final_video_path):
            print("☁️ Đang đẩy video lên Drive...")
            drive_link = upload_video_to_drive(final_video_path, FOLDER_ID)

            if drive_link:
                # Cập nhật Link vào Sheet (Apps Script sẽ tự động set status "Chưa Đăng")
                update_sheet_drive_link(SHEET_URL, row_idx, drive_link)
                print(f"✅ Hoàn tất dòng {row_idx}: {drive_link}")

            # Xóa file render xong để tiết kiệm ổ cứng (nếu cần)
            # if os.path.exists(final_video_path): os.remove(final_video_path)

        return True
    except Exception as e:
        print(f"❌ Lỗi xử lý dòng {row_idx}: {e}")
        return False

def main_loop():
    print("🚀 VIRAL BOT STARTED...")
    processed_session_links = set()

    while True:
        channels_list = load_channels_tracking()
        for item in channels_list:
            target_url = item.get("channel_url")
            last_saved_url = item.get("last_video_url")
            scan_limit = int(item.get("scan_limit", 5))
            if not target_url: continue

            video_list = get_channel_videos(target_url, limit=scan_limit)
            if not video_list: continue

            new_videos = []
            for v_link in video_list:
                if v_link == last_saved_url or v_link in processed_session_links: break
                new_videos.append(v_link)

            for new_link in reversed(new_videos):
                local_video_path = download_tiktok_video(new_link, TEMP_VIDEO_DIR)
                if local_video_path and run_ai_studio_uploader():
                    update_channel_last_video(target_url, new_link)
                    processed_session_links.add(new_link)
                    time.sleep(12)
                    current_last_row = get_last_row_index(SHEET_URL)
                    if current_last_row > 1:
                        process_viral_row(current_last_row, local_video_path, target_url)
                        if os.path.exists(local_video_path): os.remove(local_video_path)
                time.sleep(5)

        print(f"😴 Nghỉ 15 phút... ({datetime.now().strftime('%H:%M')})")
        time.sleep(900)

if __name__ == "__main__":
    main_loop()
