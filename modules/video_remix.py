import os
import requests
import shutil
import gc
import re
import time
import json
from datetime import datetime
import textwrap

# ==============================================================================
# [FIX LỖI] Vá lỗi Pillow 10+ & Import ImageDraw để vẽ chữ
# ==============================================================================
import PIL.Image
from PIL import Image, ImageDraw, ImageFont

if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS
# ==============================================================================

from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip, ColorClip, vfx, concatenate_audioclips, concatenate_videoclips
import streamlit as st
from config.settings import DEFAULT_SHEET_URL
import yt_dlp

# Import Module an toàn
try:
    from modules.tiktok_uploader import upload_video_to_tiktok
    from services.sheet_api import update_tiktok_info
    print("✅ Import các module phụ trợ thành công")
except Exception as e:
    print(f"\n❌ LỖI IMPORT: {e}\n")
    def upload_video_to_tiktok(*args, **kwargs): return None
    def update_tiktok_info(*args, **kwargs): return None

# ==============================================================================
# [FIX LỖI] CHẶN CẢNH BÁO STREAMLIT KHI CHẠY TERMINAL
# ==============================================================================
try:
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if not get_script_run_ctx():
        class ConsoleLogger:
            def info(self, msg): print(f"ℹ️ [INFO] {msg}")
            def success(self, msg): print(f"✅ [DONE] {msg}")
            def warning(self, msg): print(f"⚠️ [WARN] {msg}")
            def error(self, msg): print(f"❌ [ERROR] {msg}")
            def balloons(self): pass
            def empty(self): return self
        st = ConsoleLogger()
except: pass

# ==============================================================================
# CẤU HÌNH ĐƯỜNG DẪN CHUẨN
# ==============================================================================
CURRENT_FILE_PATH = os.path.abspath(__file__)
MODULES_DIR = os.path.dirname(CURRENT_FILE_PATH)
PROJECT_ROOT = os.path.dirname(MODULES_DIR)

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
TARGET_VIDEO_FOLDER = os.path.join(os.path.expanduser("~"), "Videos")
TEMP_REMIX_DIR = os.path.join(ASSETS_DIR, "temp_remix")
RENDER_CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "render_config.json")

if not os.path.exists(TARGET_VIDEO_FOLDER):
    try: os.makedirs(TARGET_VIDEO_FOLDER)
    except: TARGET_VIDEO_FOLDER = PROJECT_ROOT
if not os.path.exists(TEMP_REMIX_DIR): os.makedirs(TEMP_REMIX_DIR)

print(f"📂 Assets Directory: {ASSETS_DIR}")
print(f"📄 Config File: {RENDER_CONFIG_PATH}")

# ==============================================================================
# HÀM LOAD CẤU HÌNH TỪ JSON
# ==============================================================================
def load_render_config():
    config = {
        # Config Video
        "zoom_factor": 1.1,
        "manual_x_offset": 0,
        "manual_y_offset": 0,
        "cut_start_seconds": 2.0,

        # Config Assets
        "frame_filename": "fr.png",
        "font_filename": "Inter_18pt-Bold.ttf",

        # Config Logo Default
        "logo_filename": "logo.png",
        "logo_width": 150,
        "logo_x": "right",
        "logo_y": "top",
        "logo_padding": 50
    }

    if os.path.exists(RENDER_CONFIG_PATH):
        try:
            with open(RENDER_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                config.update(data)
                print(f"✅ Đã load cấu hình Render: Zoom={config['zoom_factor']}, LogoW={config['logo_width']}")
        except Exception as e:
            print(f"⚠️ Lỗi đọc render_config.json: {e}. Dùng mặc định.")
    else:
        print("⚠️ Không tìm thấy render_config.json. Dùng mặc định.")

    return config

# ==============================================================================

DOWNLOAD_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.google.com/"
}

# --- HÀM TẠO ẢNH TEXT ---
def create_text_image(text, output_path, width=1080, height=1920, font_path=None):
    try:
        if not text: return None
        img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        box_top_y = int(height * 0.68)
        box_bottom_y = int(height * 0.90)
        box_height = box_bottom_y - box_top_y

        margin_x = int(width * 0.12)
        max_text_width = width - (2 * margin_x)

        font_size = int(width / 22)
        if font_size < 30: font_size = 30

        try:
            if font_path and os.path.exists(font_path):
                font = ImageFont.truetype(font_path, font_size)
            else:
                font = ImageFont.truetype("arialbd.ttf", font_size)
        except:
            font = ImageFont.load_default()

        avg_char_width = font_size * 0.58
        chars_per_line = int(max_text_width / avg_char_width)
        wrapped_text = textwrap.fill(text.upper(), width=chars_per_line)

        bbox = draw.textbbox((0, 0), wrapped_text, font=font, align="center")
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        x = (width - text_w) / 2
        y = box_top_y + (box_height - text_h) / 2

        draw.text((x + 3, y + 3), wrapped_text, font=font, align="center", fill=(0, 0, 0, 180))
        draw.text((x, y), wrapped_text, font=font, align="center", fill="white")

        img.save(output_path, "PNG")
        return output_path
    except Exception as e:
        print(f"⚠️ Lỗi tạo text image: {e}")
        return None

# --- CÁC HÀM DOWNLOAD ---
def convert_drive_link(url):
    if "drive.google.com" in url:
        file_id = None
        patterns = [r'/file/d/([a-zA-Z0-9_-]+)', r'id=([a-zA-Z0-9_-]+)', r'/open\?id=([a-zA-Z0-9_-]+)']
        for p in patterns:
            match = re.search(p, url)
            if match:
                file_id = match.group(1)
                break
        if file_id: return f"https://drive.google.com/uc?export=download&id={file_id}"
    return url

def is_valid_video_file(file_path):
    try:
        if not os.path.exists(file_path): return False
        size = os.path.getsize(file_path)
        if size < 10000: return False
        with open(file_path, 'rb') as f:
            header = f.read(1024)
            if b"<!DOCTYPE html" in header or b"<html" in header: return False
        return True
    except: return False

def download_tiktok_via_api(url, save_path):
    print(f"⬇️ [API Mode] Đang lấy link tải TikTok: {url}")
    try:
        api_url = "https://www.tikwm.com/api/"
        headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"}
        data = {"url": url, "count": 12, "cursor": 0, "web": 1, "hd": 1}
        response = requests.post(api_url, headers=headers, data=data, timeout=20)
        js_data = response.json()
        if js_data.get('code') == 0:
            video_url = js_data.get('data', {}).get('play')
            if not video_url: return False
            if "tikwm.com" not in video_url: video_url = "https://www.tikwm.com" + video_url
            vid_res = requests.get(video_url, headers=headers, stream=True, timeout=30)
            if vid_res.status_code == 200:
                with open(save_path, 'wb') as f:
                    for chunk in vid_res.iter_content(chunk_size=8192): f.write(chunk)
                return is_valid_video_file(save_path)
        return False
    except Exception as e:
        print(f"❌ Lỗi tải API TikTok: {e}")
        return False

def download_with_ytdlp(url, output_path):
    try:
        ydl_opts = {'outtmpl': output_path, 'format': 'best[ext=mp4]/best', 'noplaylist': True, 'quiet': True, 'ignoreerrors': True, 'no_warnings': True}
        if os.path.exists(output_path): os.remove(output_path)
        with yt_dlp.YoutubeDL(ydl_opts) as ydl: ydl.download([url])
        return is_valid_video_file(output_path)
    except: return False

def download_or_copy_file(source, save_path):
    try:
        if not source: return False
        source = str(source).strip()

        if os.path.exists(source):
            print(f"📂 [Local] Phát hiện file có sẵn: {source}")
            shutil.copy2(source, save_path)
            return True

        if "tiktok.com" in source: return download_tiktok_via_api(source, save_path)
        if "drive.google.com" in source:
            drive_url = convert_drive_link(source)
            try:
                res = requests.get(drive_url, stream=True, timeout=30)
                if res.status_code == 200:
                    with open(save_path, 'wb') as f:
                        for chunk in res.iter_content(chunk_size=8192): f.write(chunk)
                    return is_valid_video_file(save_path)
            except: pass
        if source.startswith("http"):
            if download_with_ytdlp(source, save_path): return True
    except: pass
    return False

# ==================================================================================
# HÀM REMIX CHÍNH
# ==================================================================================
def create_video_from_source_video(
        audio_url, source_video_url, resolution_tuple, output_filename="video_remix.mp4",
        cover_image_path=None, text_overlay_path=None, logo_path=None, remix_type="Nhiều thoại",
        title_audio_url=None, script_url=None, row_index=None, title_tiktok=None
):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_asset_dir = os.path.join(TEMP_REMIX_DIR, timestamp)
    if not os.path.exists(temp_asset_dir): os.makedirs(temp_asset_dir)

    status_text = st.empty()
    status_text.info(f"📂 [Remix] Đang xử lý dòng {row_index}...")

    # --- LOAD CẤU HÌNH TỪ JSON ---
    config = load_render_config()

    # 1. Config Video
    ZOOM_FACTOR = float(config.get("zoom_factor", 1.1))
    MANUAL_X_OFFSET = int(config.get("manual_x_offset", 0))
    MANUAL_Y_OFFSET = int(config.get("manual_y_offset", 0))
    CUT_START_SECONDS = float(config.get("cut_start_seconds", 2.0))

    # 2. Config File Name
    FRAME_FILE = config.get("frame_filename", "fr.png")
    LOGO_FILE = config.get("logo_filename", "") # Mặc định rỗng nếu không có
    FONT_FILE = config.get("font_filename", "Inter_18pt-Bold.ttf")

    # 3. Config Logo Position
    LOGO_WIDTH = int(config.get("logo_width", 150))
    LOGO_X = config.get("logo_x", "right")
    LOGO_Y = config.get("logo_y", "top")
    LOGO_PADDING = int(config.get("logo_padding", 50))

    # 4. Đường dẫn Assets (Tự động nối path)
    FRAME_PATH = os.path.join(ASSETS_DIR, "frame", FRAME_FILE)
    LOGO_PATH = os.path.join(ASSETS_DIR, "logo", LOGO_FILE)
    FONT_PATH = os.path.join(ASSETS_DIR, "font", FONT_FILE)

    if not script_url:
        try:
            settings_path = "user_settings.json"
            if os.path.exists(settings_path):
                with open(settings_path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    script_url = settings.get("sheet_url", "")
        except: pass

    final_video = None
    audio_clips_list = []

    try:
        def_w, def_h = 1080, 1920

        # 1. Tải Video Gốc
        local_video_path = os.path.join(temp_asset_dir, "bg_video.mp4")
        if not download_or_copy_file(source_video_url, local_video_path): raise Exception("❌ Không tải được Video gốc.")
        if not is_valid_video_file(local_video_path): raise Exception("❌ File tải về bị lỗi.")

        original_clip = VideoFileClip(local_video_path)

        # Cắt video
        if original_clip.duration > CUT_START_SECONDS:
            print(f"✂️ Đang cắt {CUT_START_SECONDS}s đầu của video...")
            trimmed_clip = original_clip.subclip(CUT_START_SECONDS)
        else:
            trimmed_clip = original_clip

        # 2. Xử lý Âm Thanh
        print("🔊 Đang xử lý âm thanh...")
        if title_audio_url:
            t_path = os.path.join(temp_asset_dir, "title.mp3")
            if os.path.exists(title_audio_url): shutil.copy2(title_audio_url, t_path)
            elif download_or_copy_file(title_audio_url, t_path): pass
            if os.path.exists(t_path): audio_clips_list.append(AudioFileClip(t_path))

        if not audio_url: raise Exception("Thiếu Voice Content")
        c_path = os.path.join(temp_asset_dir, "content.mp3")
        if os.path.exists(audio_url): shutil.copy2(audio_url, c_path)
        elif not download_or_copy_file(audio_url, c_path): raise Exception("Lỗi tải Content")
        audio_clips_list.append(AudioFileClip(c_path))

        if not audio_clips_list: raise Exception("Không có file âm thanh")
        final_audio = concatenate_audioclips(audio_clips_list)
        target_duration = final_audio.duration
        print(f"⏱️ Tổng thời lượng Audio: {target_duration}s")

        # 3. Xử lý Video (Loop & Zoom & Offset)
        if trimmed_clip.duration < target_duration:
            print("🔄 Video ngắn hơn Audio -> Bật chế độ LOOP")
            base_clip = trimmed_clip.without_audio().fx(vfx.loop, duration=target_duration)
        else:
            print("✂️ Video dài hơn Audio -> Cắt bớt phần đuôi")
            base_clip = trimmed_clip.subclip(0, target_duration).without_audio()

        # Áp dụng Zoom và Offset (X, Y)
        pos_x = "center" if MANUAL_X_OFFSET == 0 else MANUAL_X_OFFSET
        pos_y = "center" if MANUAL_Y_OFFSET == 0 else MANUAL_Y_OFFSET

        print(f"🔍 Áp dụng: Zoom={ZOOM_FACTOR} | Pos=({pos_x}, {pos_y})")
        background_clip = base_clip.resize(ZOOM_FACTOR).set_position((pos_x, pos_y)).set_audio(final_audio)

        # 4. Tạo Lớp Phủ (Layers)
        black_bg = ColorClip(size=(def_w, def_h), color=(0,0,0)).set_duration(target_duration)
        layers = [black_bg, background_clip]

        # [LAYER 3] FRAME
        if os.path.exists(FRAME_PATH):
            print(f"🖼️ Đang ghép Frame: {os.path.basename(FRAME_PATH)}")
            frame_clip = ImageClip(FRAME_PATH, transparent=True).set_duration(target_duration).resize(newsize=(def_w, def_h)).set_position(("center","center"))
            layers.append(frame_clip)
        else:
            print(f"⚠️ Cảnh báo: Không tìm thấy Frame tại {FRAME_PATH}")

        # [LAYER 4] TEXT TITLE
        display_title = title_tiktok if title_tiktok else "Video Viral"
        if display_title:
            print(f"📝 Đang tạo Text Overlay: {display_title[:20]}...")
            text_img_path = os.path.join(temp_asset_dir, "title_overlay.png")
            if create_text_image(display_title, text_img_path, width=def_w, height=def_h, font_path=FONT_PATH):
                text_clip = ImageClip(text_img_path, transparent=True).set_duration(target_duration).set_position(("center", "center"))
                layers.append(text_clip)

        # [LAYER 5] LOGO (Chỉ thêm nếu file config không rỗng và file tồn tại)
        # SỬA ĐỔI: Thêm điều kiện LOGO_FILE có giá trị và là file thật
        if LOGO_FILE and len(LOGO_FILE.strip()) > 0 and os.path.exists(LOGO_PATH) and os.path.isfile(LOGO_PATH) and LOGO_WIDTH > 0:
            print(f"🖼️ Đang ghép Logo: {os.path.basename(LOGO_PATH)} (W:{LOGO_WIDTH}, Pos:{LOGO_X},{LOGO_Y})")
            logo_clip = ImageClip(LOGO_PATH, transparent=True).set_duration(target_duration).resize(width=LOGO_WIDTH)

            # Xử lý vị trí Logo
            if isinstance(LOGO_X, int) or str(LOGO_X).lstrip('-').isdigit():
                final_logo_x = int(LOGO_X)
            else:
                final_logo_x = LOGO_X

            if isinstance(LOGO_Y, int) or str(LOGO_Y).lstrip('-').isdigit():
                final_logo_y = int(LOGO_Y)
            else:
                final_logo_y = LOGO_Y

            logo_clip = logo_clip.set_position((final_logo_x, final_logo_y))

            # Chỉ thêm margin nếu không phải toạ độ số và không phải center
            if not isinstance(final_logo_x, int) and not isinstance(final_logo_y, int):
                if final_logo_x != "center" and final_logo_y != "center":
                    logo_clip = logo_clip.margin(right=LOGO_PADDING, top=LOGO_PADDING, left=LOGO_PADDING, bottom=LOGO_PADDING, opacity=0)

            layers.append(logo_clip)
        elif not LOGO_FILE or len(LOGO_FILE.strip()) == 0:
            print("🚫 LOGO đã bị tắt (Filename trong config rỗng)")
        elif LOGO_WIDTH <= 0:
            print("🚫 LOGO đã bị tắt (Width <= 0)")
        else:
            print(f"⚠️ Cảnh báo: Không tìm thấy Logo tại {LOGO_PATH}")

        # 5. Render
        status_text.info(f"🚀 Đang Render ({round(target_duration)}s)...")
        final_video = CompositeVideoClip(layers, size=(def_w, def_h)).set_duration(target_duration)

        final_output_path = os.path.join(TARGET_VIDEO_FOLDER, output_filename)
        print(f"💾 Đang lưu file tại: {final_output_path}")

        final_video.write_videofile(final_output_path, fps=30, codec='libx264', audio_codec='aac', preset='ultrafast', threads=4, verbose=False, logger=None)

        status_text.success(f"✅ Render xong: {final_output_path}")

        # 6. Auto Upload
        if row_index and script_url:
            try:
                update_tiktok_info(script_url, row_index, file_path=final_output_path)
                caption = title_tiktok if title_tiktok else "Video Remix #fyp"
                status_text.info(f"🚀 Đang đăng TikTok: {caption}...")

                tiktok_link = upload_video_to_tiktok(final_output_path, caption)

                if tiktok_link:
                    update_tiktok_info(script_url, row_index, link_tiktok=tiktok_link)
                    status_text.success(f"🎉 Đã đăng & Lưu link: {tiktok_link}")
                else:
                    status_text.warning("⚠️ Upload thất bại.")
            except Exception as e:
                print(f"❌ Lỗi Auto Upload: {e}")

        return final_output_path

    except Exception as e:
        status_text.error(f"Lỗi Remix: {e}")
        import traceback
        traceback.print_exc()
        raise e

    finally:
        try:
            for c in audio_clips_list: c.close()
            if final_video: final_video.close()
            if background_clip: background_clip.close()
            gc.collect()
            time.sleep(1)
            if os.path.exists(temp_asset_dir): shutil.rmtree(temp_asset_dir, ignore_errors=True)
        except: pass

# ==============================================================================
# HÀM TEST ĐỘC LẬP
# ==============================================================================
if __name__ == "__main__":
    print("\n🚀 BẮT ĐẦU TEST MODULE VIDEO REMIX...")

    test_video_path = os.path.join(ASSETS_DIR, "temp_downloads", "Thương các mẹ vô cùng.mp4")
    test_title_audio = os.path.join(ASSETS_DIR, "temp_voice", "title_10.mp3")
    test_content_audio = os.path.join(ASSETS_DIR, "temp_voice", "content_10.mp3")

    if not os.path.exists(test_video_path):
        print(f"❌ LỖI: Không thấy video tại {test_video_path}")
        exit()

    if not os.path.exists(test_title_audio) or not os.path.exists(test_content_audio):
        print("⚠️ Thiếu file âm thanh test! Đang tạo giả...")
        if os.path.exists(test_content_audio) and not os.path.exists(test_title_audio):
            shutil.copy(test_content_audio, test_title_audio)
        elif not os.path.exists(test_content_audio):
            print("❌ Không có file audio nào để test.")
            exit()

    print(f"🎥 Video Input: {os.path.basename(test_video_path)}")

    try:
        output = create_video_from_source_video(
            audio_url=test_content_audio,
            source_video_url=test_video_path,
            resolution_tuple=(1080, 1920),
            output_filename="TEST_FINAL_CONFIG.mp4",
            cover_image_path=None,
            text_overlay_path=None,
            logo_path=None,
            remix_type="Nhiều thoại",
            title_audio_url=test_title_audio,
            script_url=None,
            row_index=None,
            title_tiktok="TEST VIDEO REMIX FINAL"
        )

        print(f"\n✅ TEST THÀNH CÔNG!")
        print(f"📁 Video kết quả: {output}")
        try: os.startfile(os.path.dirname(output))
        except: pass

    except Exception as e:
        print(f"\n❌ TEST THẤT BẠI: {e}")
        import traceback
        traceback.print_exc()