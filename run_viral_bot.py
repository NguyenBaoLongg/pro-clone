import json
import time
import os
import glob
import requests
import logging
from datetime import datetime
import yt_dlp

# Tắt log rác của Streamlit
logging.getLogger('streamlit').setLevel(logging.ERROR)

# ==============================================================================
# IMPORT CÁC MODULE
# ==============================================================================
try:
    from services.sheet_api import (
        get_data_from_sheet,
        get_last_row_index,
        update_status_to_sheet,
        save_audio_link_to_sheet,
        save_title_audio_to_sheet
    )
    from services.tts_api import generate_voice, check_request_status
    from modules.video_remix import create_video_from_source_video
    from modules.ai_studio_uploader import run_ai_studio_uploader

except ImportError as e:
    print(f"⚠️ [CRITICAL ERROR] Thiếu module con: {e}")

# ================= CẤU HÌNH PATH =================
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(PROJECT_ROOT, "user_settings.json")
CHANNELS_FILE = os.path.join(PROJECT_ROOT, "config", "channels_tracking.json")

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
TEMP_VOICE_DIR = os.path.join(ASSETS_DIR, "temp_voice")
TEMP_VIDEO_DIR = os.path.join(ASSETS_DIR, "temp_downloads")
ACCOUNTS_FILE = os.path.join(PROJECT_ROOT, "config", "accounts.json")

# Tạo folder nếu chưa có
for d in [os.path.join(PROJECT_ROOT, "config"), ASSETS_DIR, TEMP_VOICE_DIR, TEMP_VIDEO_DIR]:
    if not os.path.exists(d): os.makedirs(d)

# ================= HELPER FUNCTIONS =================
def load_config():
    if not os.path.exists(SETTINGS_PATH):
        return None, None, None
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        return (data.get("sheet_url"), data.get("api_key"), data.get("voice_id"))

SHEET_URL, API_KEY, VOICE_ID = load_config()
last_row = get_last_row_index(SHEET_URL)
def load_channels_tracking():
    if not os.path.exists(CHANNELS_FILE):
        d = [{
            "channel_url": "https://www.tiktok.com/@example",
            "last_video_url": "",
            "scan_limit": 5,
            "video_index": 0
        }]
        os.makedirs(os.path.dirname(CHANNELS_FILE), exist_ok=True)
        with open(CHANNELS_FILE, "w", encoding="utf-8") as f: json.dump(d, f, indent=4)
        return d
    with open(CHANNELS_FILE, "r", encoding="utf-8") as f: return json.load(f)

def update_channel_last_video(target_channel_url, new_video_url):
    """
    [FIXED] Đã xóa lệnh break để cập nhật TOÀN BỘ các dòng config trùng URL.
    Ngăn chặn việc upload lặp lại nếu file config có duplicate channel.
    """
    channels = load_channels_tracking()
    updated = False

    # Chuẩn hóa URL đầu vào để so sánh chính xác
    target_input_url = target_channel_url.strip().rstrip("/")

    for ch in channels:
        current_db_url = ch.get("channel_url", "").strip().rstrip("/")

        if current_db_url == target_input_url:
            ch["last_video_url"] = new_video_url
            updated = True
            # ĐÃ XÓA: break (Để đảm bảo nếu config có 2 dòng giống nhau thì update cả 2)

    if updated:
        with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
            json.dump(channels, f, indent=4, ensure_ascii=False)
        print(f"   💾 [DATABASE] Đã cập nhật link: {new_video_url}")

def clear_temp_folder():
    """Dọn dẹp cả Video và Voice cũ"""
    for f in glob.glob(os.path.join(TEMP_VIDEO_DIR, "*")):
        try: os.remove(f)
        except: pass
    for f in glob.glob(os.path.join(TEMP_VOICE_DIR, "*")):
        try: os.remove(f)
        except: pass

# ==============================================================================
# HÀM LẤY LINK VIDEO (CRAWL)
# ==============================================================================
def get_channel_videos(channel_url, limit=5):
    print(f"🔍 Quét kênh (yt-dlp): {channel_url} [Limit: {limit}]")
    ydl_opts = {
        'quiet': True, 'extract_flat': True, 'playlistend': limit,
        'ignoreerrors': True, 'no_warnings': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    video_links = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
            if 'entries' in info:
                for entry in info['entries']:
                    if entry:
                        url = entry.get('url') or entry.get('webpage_url')
                        if url: video_links.append(url)
    except Exception as e:
        print(f"⚠️ Lỗi quét kênh: {e}")
    return video_links

# ==============================================================================
# DOWNLOADERS (ĐÃ CẬP NHẬT RAPIDAPI)
# ==============================================================================
def download_via_tikwm(tiktok_url, save_path):
    print("   ⚠️ [Backup 1] Đang thử tải bằng TikWM...")
    try:
        res = requests.post("https://www.tikwm.com/api/", data={"url": tiktok_url, "hd": 1}, timeout=30).json()
        vid_url = res.get("data", {}).get("hdplay") or res.get("data", {}).get("play")
        if vid_url:
            if vid_url.startswith("/"): vid_url = "https://www.tikwm.com" + vid_url
            with requests.get(vid_url, stream=True) as r:
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192): f.write(chunk)
            if os.path.exists(save_path) and os.path.getsize(save_path) > 10000: return True
    except: pass
    return False

def download_via_rapidapi(tiktok_url, save_path):
    print("   ⚠️ [Backup 2] Đang thử tải bằng RapidAPI...")
    url = "https://tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com/rich_response/index"
    querystring = {"url": tiktok_url}
    headers = {
        "x-rapidapi-key": "ce8791a081mshc9682b7502e42edp16a6e4jsnea812c96c0d1",
        "x-rapidapi-host": "tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com"
    }

    try:
        response = requests.get(url, headers=headers, params=querystring, timeout=30)
        data = response.json()

        download_url = None
        if "data" in data and "videos" in data["data"]:
            download_url = data["data"]["videos"][0]

        if download_url:
            print(f"      🔗 Link RapidAPI: {download_url[:50]}...")
            with requests.get(download_url, stream=True) as r:
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192): f.write(chunk)

            if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
                return True
        else:
            print("      ❌ RapidAPI không trả về link video.")

    except Exception as e:
        print(f"      ❌ Lỗi RapidAPI: {e}")

    return False

def download_tiktok_video(url):
    # clear_temp_folder()
    print(f"⬇️ Đang tải video: {url}")
    final_path = os.path.join(TEMP_VIDEO_DIR, 'source_video.mp4')

    try:
        ydl_opts = {'outtmpl': final_path, 'format': 'best[ext=mp4]/best', 'quiet': True, 'no_warnings': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl: ydl.download([url])
        if os.path.exists(final_path) and os.path.getsize(final_path) > 10000:
            print("   ✅ yt-dlp: OK.")
            return os.path.abspath(final_path)
    except: pass

    if not os.path.exists(final_path) or os.path.getsize(final_path) < 1000:
        if download_via_tikwm(url, final_path):
            print("   ✅ TikWM: OK.")
            return os.path.abspath(final_path)

    if not os.path.exists(final_path) or os.path.getsize(final_path) < 1000:
        if download_via_rapidapi(url, final_path):
            print("   ✅ RapidAPI: OK.")
            return os.path.abspath(final_path)

    print("❌ Thất bại: Không tải được video từ nguồn nào.")
    return None

# ==============================================================================
# TTS HELPER
# ==============================================================================
def download_audio_locally(url, filename):
    try:
        save_path = os.path.join(TEMP_VOICE_DIR, filename)
        with open(save_path, 'wb') as f: f.write(requests.get(url).content)
        return os.path.abspath(save_path)
    except: return None

def handle_tts_process(text, voice_id, prefix, row_idx):
    if not text: return None, None
    print(f"   🔊 Tạo voice ({prefix})...")
    req_id = generate_voice(API_KEY, text, voice_id, 1.1, 1.0)
    if req_id:
        for _ in range(60):
            time.sleep(2)
            res = check_request_status(API_KEY, req_id)
            if res and res.get("audio_link"):
                path = download_audio_locally(res["audio_link"], f"{prefix}_{row_idx}.mp3")
                return res["audio_link"], path
    return None, None

# ==============================================================================
# MAIN PROCESSING FUNCTION
# ==============================================================================
def process_viral_row(row_idx, local_video_path, current_channel_link):
    """
    Hàm xử lý chính: Đọc Sheet -> TTS -> Remix (theo config json) -> Upload
    """
    print(f"\n⚙️ [PROCESS] Xử lý dòng Sheet: {row_idx}")

    t_path = None
    c_path = None
    is_success = False

    if not local_video_path or not os.path.exists(local_video_path):
        print("❌ Lỗi: Video gốc không tồn tại.")
        return False

    # 1. LẤY DỮ LIỆU SHEET
    data = get_data_from_sheet(SHEET_URL, row_idx)
    if not data:
        print("❌ Lỗi: Không đọc được dữ liệu Sheet.")
        return False

    try:
        script_intro = data[1]
        script_content = data[2]
        sheet_caption = data[8]
        if not sheet_caption: sheet_caption = script_intro
        if not script_intro: script_intro = "Video Viral"

    except Exception as e:
        print(f"⚠️ Lỗi parse dữ liệu sheet: {e}")
        return False

    # 2. TẠO VOICE
    t_link, t_path = handle_tts_process(script_intro, VOICE_ID, "title", row_idx)
    c_link, c_path = handle_tts_process(script_content, VOICE_ID, "content", row_idx)

    if t_link: save_title_audio_to_sheet(SHEET_URL, row_idx, t_link)
    if c_link: save_audio_link_to_sheet(SHEET_URL, row_idx, c_link)

    final_audio_intro = t_path if t_path else t_link
    final_audio_content = c_path if c_path else c_link

    if not final_audio_content:
        print("❌ Lỗi: Không tạo được Voice Content.")
        return False

    try:
        # 3. GỌI HÀM REMIX
        final_video = create_video_from_source_video(
            audio_url=final_audio_content,
            source_video_url=local_video_path,
            resolution_tuple=(1080, 1920),
            output_filename=f"viral_{row_idx}_{int(time.time())}.mp4",
            title_audio_url=final_audio_intro,
            title_tiktok=script_intro,
            content_text=script_intro,
            target_channel_url=current_channel_link,
            script_url=SHEET_URL,
            row_index=row_idx
        )

        # 4. UPLOAD TIKTOK
        # if final_video and os.path.exists(final_video):
        #
        #     acc_info = get_account_config()
        #     tk_id = acc_info.get("tiktok_id", "").replace("@", "")
        #     raw_tags = acc_info.get("hashtag", "")
        #     processed_hashtags = ""
        #     if raw_tags:
        #         tag_list = [f"#{t.strip()}" for t in raw_tags.split(",") if t.strip()]
        #         processed_hashtags = " ".join(tag_list)
        #     final_caption = f"{sheet_caption}\n.\n{processed_hashtags}"
        #
        #     print(f"   🚀 Uploading TikTok: {final_caption}")
        #
        #
        #     # [FIXED] Thêm log để chắc chắn chỉ gọi 1 lần
        #     print(f"   ⏳ Đang gửi yêu cầu upload...")
        #     link = upload_video_to_tiktok(final_video, final_caption)
        #     if link:
        #         update_tiktok_info(SHEET_URL, last_row, link_tiktok=link)
        #
        #     else:
        #         print("⚠️ Upload thất bại hoặc không lấy được link.")
        # else:
        #     print("❌ Lỗi: Không tìm thấy file video cuối cùng để upload.")

    except Exception as e:
        print(f"❌ Lỗi quá trình Remix/Upload: {e}")
        import traceback
        traceback.print_exc()

    # finally:
    #     print("   🧹 Cleanup temp files...")
    #     try:
    #         if t_path and os.path.exists(t_path): os.remove(t_path)
    #         if c_path and os.path.exists(c_path): os.remove(c_path)
    #     except: pass

    return is_success

def get_account_config():
    if not os.path.exists(ACCOUNTS_FILE): return {}
    try:
        with open(ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and len(data) > 0:
            return data[0]
        return {}
    except: return {}

# ==============================================================================
# MAIN LOOP
# ==============================================================================
def main_loop():
    print("==================================================")
    print("🤖 VIRAL BOT: AUTO CLONE SYSTEM (FIXED V3.1)")
    print("==================================================")

    # [FIXED] Cache để tránh xử lý trùng link trong cùng 1 phiên chạy
    processed_session_links = set()

    while True:
        channels_list = load_channels_tracking()
        print(f"\n⏰ [{datetime.now().strftime('%H:%M')}] Quét {len(channels_list)} kênh...")

        for idx, item in enumerate(channels_list):
            target_url = item.get("channel_url")
            last_saved_url = item.get("last_video_url")

            target_index = int(item.get("video_index", 0))
            scan_limit = int(item.get("scan_limit", 5))
            if scan_limit <= target_index: scan_limit = target_index + 3

            if not target_url: continue
            print(f"\n📺 Kênh {idx+1}: {target_url} (Target Index: {target_index})")

            # 1. QUÉT VIDEO
            video_list = get_channel_videos(target_url, limit=scan_limit)
            if not video_list:
                print("⚠️ Không lấy được danh sách video."); continue

            # 2. CHỌN VIDEO THEO INDEX
            if len(video_list) > target_index:
                new_link = video_list[target_index]
            else:
                print(f"⚠️ Không đủ video (Found: {len(video_list)}, Need Index: {target_index})."); continue

            # [FIXED] Kiểm tra trùng lặp kép (DB + Session)
            if new_link == last_saved_url:
                print(f"💤 Video này đã xử lý (DB): {new_link}")
                continue

            if new_link in processed_session_links:
                print(f"💤 Video này đã xử lý (Session): {new_link}")
                # Cập nhật DB cho chắc ăn nếu session thấy đã làm
                update_channel_last_video(target_url, new_link)
                continue

            # 3. KIỂM TRA & XỬ LÝ
            print(f"🔥 PHÁT HIỆN VIDEO MỚI: {new_link}")

            # Tải Video (Với Backup RapidAPI)
            local_video_path = download_tiktok_video(new_link)

            if local_video_path:
                print("🚀 Kích hoạt AI Studio (Extract Text)...")
                ai_success = run_ai_studio_uploader()

                if ai_success:
                    print("✅ AI Studio: Thành công.")

                    # [IMPORTANT] Cập nhật DB NGAY LẬP TỨC trước khi process
                    update_channel_last_video(target_url, new_link)
                    processed_session_links.add(new_link)

                    print("⏳ Đợi 10s để Sheet cập nhật dữ liệu từ AI...")
                    time.sleep(10)

                    if last_row > 1:
                        success = process_viral_row(last_row, local_video_path, target_url)

                        if success:
                            print("✅ Hoàn tất quy trình.")
                            try: os.remove(local_video_path)
                            except: pass
                else:
                    print("⚠️ AI Studio thất bại. Bỏ qua video này.")
            else:
                print("❌ Lỗi tải video nguồn (đã thử 3 cách).")

            time.sleep(5)

        print("\n😴 Nghỉ 15 phút trước khi quét lại...")
        time.sleep(900)

if __name__ == "__main__":
    try:
        main_loop()
    except KeyboardInterrupt: print("\n🛑 Bot stopped.")