import os
import json
import requests
import yt_dlp
import shutil

# Xác định đường dẫn gốc dự án
MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(MODULE_DIR)
RAPID_CONFIG_FILE = os.path.join(PROJECT_ROOT, "config", "rapid_api.json")

def load_rapid_config():
    """Hàm đọc cấu hình RapidAPI từ file JSON"""
    if not os.path.exists(RAPID_CONFIG_FILE):
        default_data = {
            "host": "tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com",
            "endpoint": "https://tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com/vid/index",
            "keys": ["YOUR_RAPID_API_KEY_HERE"]
        }
        return default_data
    try:
        with open(RAPID_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

# --- PHẦN 1: CRAWLER (LẤY LINK VIDEO) ---

def get_videos_via_rapidapi(channel_url, limit=5):
    """Sử dụng RapidAPI quét danh sách video nếu yt-dlp thất bại"""
    config = load_rapid_config()
    username = channel_url.split('/')[-1] if '@' in channel_url else channel_url

    headers = {
        "x-rapidapi-key": config.get("keys", [""])[0],
        "x-rapidapi-host": config.get("host", "")
    }

    video_links = []
    try:
        url = "https://tiktok-downloader-download-tiktok-videos-without-watermark.p.rapidapi.com/index"
        response = requests.get(url, headers=headers, params={"username": username}, timeout=20)
        data = response.json()
        if data.get("code") == 0 and "data" in data:
            items = data["data"].get("videos", [])
            for item in items[:limit]:
                vid_id = item.get("video_id")
                if vid_id:
                    video_links.append(f"https://www.tiktok.com/{username}/video/{vid_id}")
    except: pass
    return video_links

def get_channel_videos(channel_url, limit=5):
    """Hàm tổng hợp lấy link video"""
    ydl_opts = {
        'quiet': True, 'extract_flat': True, 'playlistend': limit,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    video_links = []
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(channel_url, download=False)
            if info and 'entries' in info:
                video_links = [e.get('url') or e.get('webpage_url') for e in info['entries'] if e]
    except: pass

    if not video_links:
        video_links = get_videos_via_rapidapi(channel_url, limit)
    return [v for v in video_links if v]

# --- PHẦN 2: DOWNLOADER (TẢI FILE) ---

def download_via_tikwm(url, save_path):
    try:
        api_url = "https://www.tikwm.com/api/"
        res = requests.post(api_url, data={'url': url, 'hd': 1}, timeout=15).json()
        if res.get('code') == 0:
            v_url = "https://www.tikwm.com" + res['data']['play']
            with open(save_path, 'wb') as f: f.write(requests.get(v_url).content)
            return True
    except: return False

def download_via_rapidapi(tiktok_url, save_path):
    config = load_rapid_config()
    keys = config.get("keys", [])
    host = config.get("host", "")
    api_url = config.get("endpoint", "")

    for key in keys:
        try:
            resp = requests.get(api_url, headers={"x-rapidapi-key": key, "x-rapidapi-host": host}, params={"url": tiktok_url}, timeout=20)
            if resp.status_code == 429: continue
            result = resp.json()
            download_url = None
            if isinstance(result, list) and len(result) > 0: download_url = result[0]
            elif isinstance(result, dict):
                download_url = result.get("video", [None])[0] if isinstance(result.get("video"), list) else result.get("video")
                if not download_url: download_url = result.get("play")

            if download_url:
                with requests.get(download_url, stream=True) as r:
                    with open(save_path, 'wb') as f: shutil.copyfileobj(r.raw, f)
                return True
        except: continue
    return False

def download_tiktok_video(url, temp_dir):
    """Hàm tải video chính với quy trình 3 bước"""
    video_id = url.split('/')[-1].split('?')[0]
    final_path = os.path.join(temp_dir, f"src_{video_id}.mp4")
    if os.path.exists(final_path): os.remove(final_path)

    # 1. TikWM
    if download_via_tikwm(url, final_path): return final_path

    # 2. RapidAPI
    if download_via_rapidapi(url, final_path): return final_path

    # 3. yt-dlp
    try:
        ydl_opts = {'outtmpl': final_path, 'format': 'best', 'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl: ydl.download([url])
        return final_path if os.path.exists(final_path) else None
    except: return None