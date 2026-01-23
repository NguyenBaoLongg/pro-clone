import json
import time
import os
import sys
import glob
import requests
import shutil
import logging
from datetime import datetime
import yt_dlp
from playwright.sync_api import sync_playwright

# Tắt log rác của Streamlit
logging.getLogger('streamlit').setLevel(logging.ERROR)

# Import Modules
from services.sheet_api import get_data_from_sheet, get_last_row_index, update_status_to_sheet
from services.tts_api import generate_voice, check_request_status
from modules.video_remix import create_video_from_source_video
from modules.tiktok_uploader import upload_video_to_tiktok
from modules.ai_studio_uploader import run_ai_studio_uploader

# ================= CẤU HÌNH PATH =================
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(PROJECT_ROOT, "user_settings.json")
CHANNELS_FILE = os.path.join(PROJECT_ROOT, "config", "channels_tracking.json")

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
TEMP_VOICE_DIR = os.path.join(ASSETS_DIR, "temp_voice")
TEMP_VIDEO_DIR = os.path.join(ASSETS_DIR, "temp_downloads")

for d in [os.path.join(PROJECT_ROOT, "config"), ASSETS_DIR, TEMP_VOICE_DIR, TEMP_VIDEO_DIR]:
    if not os.path.exists(d): os.makedirs(d)

# ================= HELPER FUNCTIONS =================
def load_config():
    if not os.path.exists(SETTINGS_PATH): sys.exit(1)
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        return (data.get("sheet_url"), data.get("api_key"), data.get("voice_id"))

SHEET_URL, API_KEY, VOICE_ID = load_config()

def load_channels_tracking():
    if not os.path.exists(CHANNELS_FILE):
        d = [{"channel_url": "https://www.tiktok.com/@example", "last_video_url": ""}]
        with open(CHANNELS_FILE, "w", encoding="utf-8") as f: json.dump(d, f, indent=4)
        return d
    with open(CHANNELS_FILE, "r", encoding="utf-8") as f: return json.load(f)

# [QUAN TRỌNG] Hàm cập nhật chính xác object của kênh đang quét
def update_channel_last_video(target_channel_url, new_video_url):
    """
    Chỉ cập nhật last_video_url cho kênh có channel_url trùng khớp với target_channel_url.
    """
    channels = load_channels_tracking()
    updated = False

    for ch in channels:
        # So sánh chính xác link kênh (xóa dấu / ở cuối nếu có để tránh lỗi)
        current_db_url = ch.get("channel_url", "").strip().rstrip("/")
        target_input_url = target_channel_url.strip().rstrip("/")

        if current_db_url == target_input_url:
            ch["last_video_url"] = new_video_url
            updated = True
            print(f"   💾 [DATABASE] Đã cập nhật link mới cho kênh: {target_channel_url}")
            break # Tìm thấy và update xong thì thoát vòng lặp ngay

    if updated:
        with open(CHANNELS_FILE, "w", encoding="utf-8") as f:
            json.dump(channels, f, indent=4, ensure_ascii=False)
    else:
        print(f"   ⚠️ Lỗi: Không tìm thấy kênh {target_channel_url} trong file config để cập nhật.")

def clear_temp_folder():
    """Xóa file cũ trước khi tải mới"""
    for f in glob.glob(os.path.join(TEMP_VIDEO_DIR, "*")):
        try: os.remove(f)
        except: pass

def download_via_rapidapi(tiktok_url, save_path):
    """Hàm tải dự phòng bằng RapidAPI"""
    print("   ⚠️ Chuyển sang tải bằng RapidAPI...")
    try:
        api_url = "https://tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com/rich_response/index"
        querystring = {"url": tiktok_url}
        headers = {
            "x-rapidapi-key": "ce8791a081mshc9682b7502e42edp16a6e4jsnea812c96c0d1", # Key của bạn
            "x-rapidapi-host": "tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com"
        }

        # Gọi API lấy link tải
        response = requests.get(api_url, headers=headers, params=querystring, timeout=30)
        data = response.json()

        # Phân tích JSON để lấy link video HD (không logo)
        # Cấu trúc JSON thường là: data -> movies -> url_list -> url (hoặc tương tự tùy API)
        # Dưới đây là logic dò tìm link phổ biến của API này
        download_url = None

        # Cách 1: Lấy từ videos -> play (hd)
        if "data" in data and "videos" in data["data"]:
            download_url = data["data"]["videos"].get("play")

        # Fallback các trường khác nếu API thay đổi cấu trúc
        if not download_url and "data" in data:
            download_url = data["data"].get("hdplay") or data["data"].get("play")

        if download_url:
            print(f"   🔗 Tìm thấy link tải: {download_url[:50]}...")
            # Tải file về
            video_bytes = requests.get(download_url, stream=True).content
            with open(save_path, "wb") as f:
                f.write(video_bytes)

            if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
                print("   ✅ RapidAPI: Tải thành công!")
                return True
        else:
            print("   ❌ RapidAPI: Không tìm thấy link download trong JSON trả về.")
            # print(data) # Uncomment để debug nếu cần

    except Exception as e:
        print(f"   ❌ Lỗi RapidAPI: {e}")

    return False

def download_via_tikwm(tiktok_url, save_path):
    """Backup 1: Tải qua TikWM.com (Miễn phí, không cần Key, rất ổn định)"""
    print("   ⚠️ [Backup 1] Đang thử tải bằng TikWM...")
    try:
        api_url = "https://www.tikwm.com/api/"
        data = {"url": tiktok_url, "count": 12, "cursor": 0, "web": 1, "hd": 1}

        # Gửi request
        res = requests.post(api_url, data=data, timeout=30)
        js = res.json()

        if js.get("code") == 0:
            # Lấy link HD (hdplay) hoặc link thường (play)
            video_url = js.get("data", {}).get("hdplay") or js.get("data", {}).get("play")

            if video_url:
                # Nếu link là relative path (bắt đầu bằng /) thì thêm domain
                if video_url.startswith("/"):
                    video_url = "https://www.tikwm.com" + video_url

                print(f"   🔗 TikWM Link: {video_url[:50]}...")

                # Tải file
                with requests.get(video_url, stream=True) as r:
                    r.raise_for_status()
                    with open(save_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)

                if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
                    print("   ✅ TikWM: Tải thành công!")
                    return True
        else:
            print(f"   ❌ TikWM lỗi code: {js.get('msg')}")

    except Exception as e:
        print(f"   ❌ Lỗi TikWM: {e}")
    return False

def download_via_tikwm(tiktok_url, save_path):
    """Backup 1: Tải qua TikWM.com (Miễn phí, không cần Key, rất ổn định)"""
    print("   ⚠️ [Backup 1] Đang thử tải bằng TikWM...")
    try:
        api_url = "https://www.tikwm.com/api/"
        data = {"url": tiktok_url, "count": 12, "cursor": 0, "web": 1, "hd": 1}

        # Gửi request
        res = requests.post(api_url, data=data, timeout=30)
        js = res.json()

        if js.get("code") == 0:
            # Lấy link HD (hdplay) hoặc link thường (play)
            video_url = js.get("data", {}).get("hdplay") or js.get("data", {}).get("play")

            if video_url:
                # Nếu link là relative path (bắt đầu bằng /) thì thêm domain
                if video_url.startswith("/"):
                    video_url = "https://www.tikwm.com" + video_url

                print(f"   🔗 TikWM Link: {video_url[:50]}...")

                # Tải file
                with requests.get(video_url, stream=True) as r:
                    r.raise_for_status()
                    with open(save_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)

                if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
                    print("   ✅ TikWM: Tải thành công!")
                    return True
        else:
            print(f"   ❌ TikWM lỗi code: {js.get('msg')}")

    except Exception as e:
        print(f"   ❌ Lỗi TikWM: {e}")
    return False

def download_via_rapidapi(tiktok_url, save_path):
    """Backup 2: Tải qua RapidAPI (Cần Key)"""
    print("   ⚠️ [Backup 2] Đang thử tải bằng RapidAPI...")
    try:
        url = "https://tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com/rich_response/index"
        querystring = {"url": tiktok_url}
        headers = {
            "x-rapidapi-key": "ce8791a081mshc9682b7502e42edp16a6e4jsnea812c96c0d1", # Key của bạn
            "x-rapidapi-host": "tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com"
        }

        response = requests.get(url, headers=headers, params=querystring, timeout=30)
        data = response.json()

        # Logic phân tích JSON của API này
        download_url = None

        # Tìm trong videos -> play
        if "data" in data and "videos" in data["data"]:
            download_url = data["data"]["videos"].get("play")

        # Fallback tìm các key khác
        if not download_url and "data" in data:
            download_url = data["data"].get("hdplay") or data["data"].get("play")

        if download_url:
            print(f"   🔗 RapidAPI Link: {download_url[:50]}...")
            with requests.get(download_url, stream=True) as r:
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192): f.write(chunk)

            if os.path.exists(save_path) and os.path.getsize(save_path) > 10000:
                print("   ✅ RapidAPI: Tải thành công!")
                return True
        else:
            print("   ❌ RapidAPI: Không tìm thấy link video.")

    except Exception as e:
        print(f"   ❌ Lỗi RapidAPI: {e}")
    return False

def download_tiktok_video(url):
    """Hàm tải chính: yt-dlp -> TikWM -> RapidAPI"""
    clear_temp_folder()
    print(f"⬇️ Đang tải video: {url}")

    final_path = os.path.join(TEMP_VIDEO_DIR, 'source_video.mp4')

    # 1. Thử yt-dlp (Nhanh nhất)
    try:
        ydl_opts = {
            'outtmpl': final_path,
            'format': 'best[ext=mp4]/best',
            'quiet': True, 'noplaylist': True, 'no_warnings': True
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        if os.path.exists(final_path) and os.path.getsize(final_path) > 10000:
            print(f"   ✅ yt-dlp: Tải thành công.")
            return os.path.abspath(final_path)
    except Exception as e:
        print(f"   ⚠️ yt-dlp thất bại: {e}")

    # 2. Thử TikWM (Ổn định, miễn phí)
    if not os.path.exists(final_path):
        if download_via_tikwm(url, final_path):
            return os.path.abspath(final_path)

    # 3. Thử RapidAPI (Tốn tiền, dự phòng cuối)
    if not os.path.exists(final_path):
        if download_via_rapidapi(url, final_path):
            return os.path.abspath(final_path)

    return None

def download_audio_locally(url, filename):
    try:
        save_path = os.path.join(TEMP_VOICE_DIR, filename)
        requests.get(url, stream=True)
        with open(save_path, 'wb') as f: f.write(requests.get(url).content)
        return os.path.abspath(save_path)
    except: return None

def handle_tts_process(text, voice_id, prefix, row_idx):
    if not text: return None, None
    print(f"   🔊 Tạo voice ({prefix})...")
    req_id = generate_voice(API_KEY, text, voice_id, 1.0, 1.0)
    if req_id:
        for _ in range(60):
            time.sleep(2)
            res = check_request_status(API_KEY, req_id)
            if res and res.get("audio_link"):
                path = download_audio_locally(res["audio_link"], f"{prefix}_{row_idx}.mp3")
                return res["audio_link"], path
    return None, None

def process_viral_row(row_idx, local_video_path):
    print(f"\n⚙️ [PROCESS] Remix dòng {row_idx}...")
    if not local_video_path or not os.path.exists(local_video_path):
        print("❌ Lỗi: File video gốc không tồn tại.")
        return False

    data = get_data_from_sheet(SHEET_URL, row_idx)
    if not data: return False

    try: title_text = data[1]; content_text = data[2]; title_tiktok = data[1]
    except: title_tiktok = "Video Viral #fyp"

    t_link, t_path = handle_tts_process(title_text, VOICE_ID, "title", row_idx)
    c_link, c_path = handle_tts_process(content_text, VOICE_ID, "content", row_idx)

    final_content = c_path if c_path else c_link
    final_title = t_path if t_path else t_link

    if not final_content: print("❌ Lỗi Voice."); return False

    try:
        final_video = create_video_from_source_video(
            audio_url=final_content,
            source_video_url=local_video_path, # Dùng file local truyền vào
            resolution_tuple=(1080, 1920),
            output_filename=f"viral_{row_idx}_{int(time.time())}.mp4",
            cover_image_path=None, text_overlay_path=None, logo_path=None,
            remix_type="Nhiều thoại", title_audio_url=final_title,
            script_url=None, row_index=None, title_tiktok=title_tiktok
        )
    except Exception as e: print(f"❌ Lỗi Remix: {e}"); return False

    if final_video and os.path.exists(final_video):
        print(f"   🚀 Uploading TikTok: {title_tiktok}")
        link = upload_video_to_tiktok(final_video, title_tiktok)
        if link:
            update_status_to_sheet(SHEET_URL, row_idx, link)
            print(f"   ✅ SUCCESS: {link}")
            try: os.remove(final_video)
            except: pass
            return True
    return False

def get_latest_video_from_channel(channel_url):
    print(f"🕵️ Check kênh: {channel_url}")
    latest_link = None

    # Fix lỗi EventLoop trên Windows
    if sys.platform == 'win32':
        import asyncio; asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        # [THAY ĐỔI Ở ĐÂY] headless=False để hiện trình duyệt
        browser = p.chromium.launch(
            headless=False,  # <--- Đổi thành False để mở Chrome lên
            args=[
                "--disable-blink-features=AutomationControlled", # Che giấu bot
                "--start-maximized" # Mở full màn hình cho dễ nhìn
            ]
        )

        # Thêm viewport=None để nhận kích thước full màn hình
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport=None
        )

        page = context.new_page()
        try:
            # Script chống phát hiện Webdriver
            page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

            page.goto(channel_url, timeout=30000)

            # Đợi video load
            try: page.wait_for_selector('[data-e2e="user-post-item"]', timeout=10000)
            except: pass

            # Lấy link
            first = page.locator('[data-e2e="user-post-item"] a').first
            if first.count() > 0:
                latest_link = first.get_attribute("href")
                print(f"   🔗 Link: {latest_link}")
            else:
                print("   ⚠️ Không tìm thấy video (hoặc bị Captcha).")

        except Exception as e:
            print(f"   ⚠️ Lỗi Crawl: {e}")
        finally:
            browser.close()

    return latest_link

# ==============================================================================
# MAIN LOOP
# ==============================================================================
def main_loop():
    print("==================================================")
    print("🤖 VIRAL BOT: AUTO CLONE SYSTEM")
    print("==================================================")

    while True:
        # Load lại danh sách kênh mỗi vòng lặp để cập nhật nếu file config thay đổi
        channels_list = load_channels_tracking()
        print(f"\n⏰ [{datetime.now().strftime('%H:%M')}] Quét {len(channels_list)} kênh...")

        for idx, item in enumerate(channels_list):
            target_url = item.get("channel_url")
            last_saved_url = item.get("last_video_url")

            if not target_url: continue

            print(f"\n📺 Kênh {idx+1}: {target_url}")

            # 1. Lấy Link mới
            new_link = get_latest_video_from_channel(target_url)

            if new_link and new_link != last_saved_url:
                print(f"🔥 VIDEO MỚI: {new_link}")

                # 2. Tải video về Local
                local_video_path = download_tiktok_video(new_link)

                if local_video_path:
                    # 3. Chạy AI Studio (Truyền đường dẫn file local)
                    print("🚀 Kích hoạt AI Studio...")
                    ai_success = run_ai_studio_uploader()

                    if ai_success:
                        print("✅ AI Studio Xong.")

                        # 4. [QUAN TRỌNG] Cập nhật Link mới cho ĐÚNG kênh này
                        update_channel_last_video(target_url, new_link)

                        print("⏳ Đợi 10s đồng bộ Sheet...")
                        time.sleep(10)

                        # 5. Remix & Upload
                        last_row = get_last_row_index(SHEET_URL)
                        if last_row > 1:
                            success = process_viral_row(last_row, local_video_path)
                            if success:
                                print("🧹 Done. Xóa video gốc.")
                                try: os.remove(local_video_path)
                                except: pass
                    else:
                        print("⚠️ AI Studio thất bại (Sẽ thử lại lần sau).")
                else:
                    print("❌ Lỗi tải video từ TikTok.")
            else:
                print("💤 Chưa có video mới.")

            # Nghỉ 10s chuyển kênh
            time.sleep(10)

        print("\n😴 Nghỉ 15 phút...")
        time.sleep(900)

if __name__ == "__main__":
    try: main_loop()
    except KeyboardInterrupt: print("\n🛑 Stop.")