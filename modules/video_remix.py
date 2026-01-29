import os
import requests
import shutil
import re
import json
from datetime import datetime
import textwrap
import PIL.Image
import logging
from PIL import Image, ImageDraw, ImageFont, ImageColor
logging.getLogger('streamlit').setLevel(logging.ERROR)
if not hasattr(PIL.Image, 'ANTIALIAS'):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip, ColorClip, vfx, concatenate_audioclips, concatenate_videoclips
import streamlit as st
import yt_dlp

try:
    from modules.tiktok_uploader import upload_video_to_tiktok
    from services.sheet_api import update_tiktok_info
except Exception as e:
    def upload_video_to_tiktok(*args, **kwargs): return None
    def update_tiktok_info(*args, **kwargs): return None

# ==============================================================================
# CẤU HÌNH ĐƯỜNG DẪN
# ==============================================================================
CURRENT_FILE_PATH = os.path.abspath(__file__)
MODULES_DIR = os.path.dirname(CURRENT_FILE_PATH)
PROJECT_ROOT = os.path.dirname(MODULES_DIR)

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
TEMP_REMIX_DIR = os.path.join(ASSETS_DIR, "temp_remix")
FRAME_DIR = os.path.join(ASSETS_DIR, "frame")
LOGO_DIR = os.path.join(ASSETS_DIR, "logo")
FONT_DIR = os.path.join(ASSETS_DIR, "font")

TARGET_VIDEO_FOLDER = os.path.join(os.path.expanduser("~"), "Videos")
RENDER_CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "render_config.json")

for d in [TARGET_VIDEO_FOLDER, TEMP_REMIX_DIR, FRAME_DIR, LOGO_DIR, FONT_DIR]:
    os.makedirs(d, exist_ok=True)

# ==============================================================================
# HÀM LOAD CẤU HÌNH (ĐÃ CẬP NHẬT ĐỌC 2 CẤU HÌNH TEXT)
# ==============================================================================
def normalize_url(url):
    if not url: return ""
    url = str(url).lower().strip()
    url = url.replace("https://", "").replace("http://", "").replace("www.", "")
    return url.rstrip('/')

def load_render_config(target_channel_url=None):
    default_config = {
        "channel_url": "default",
        "title_settings": {"source_start": 0, "source_end": 5.0, "zoom_factor": 1.4, "manual_x_offset": "center", "manual_y_offset": "center"},
        "content_settings": {"source_start": 5.0, "source_end": "auto", "zoom_factor": 1.1, "manual_x_offset": 0, "manual_y_offset": 0},

        # --- Cấu hình Text Intro (Đoạn 1) ---
        "text_overlay_settings": {
            "font_filename": "arialbd.ttf", "font_size": 0, "text_color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 2,
            "box_width_percentage": 0.85, "box_y_start": 0.70, "box_y_end": 0.90, "alignment": "center",
            "shadow_color": "#000000",
            "shadow_offset_x": 0,
            "shadow_offset_y": 0
        },

        # --- [MỚI] Cấu hình Text Content (Đoạn 2) ---
        "text_content_settings": {
            "font_filename": "arialbd.ttf", "font_size": 35, "text_color": "#FFFFFF", "stroke_color": "#000000", "stroke_width": 2,
            "box_width_percentage": 0.85, "box_y_start": 0.15, "box_y_end": 0.30, "alignment": "center",
            "shadow_color": "#000000",
            "shadow_offset_x": 0,
            "shadow_offset_y": 0
        },

        "assets": {
            "title_frame_filename": "",   # <--- Frame Intro
            "content_frame_filename": "", # <--- Frame Main
            "logo_filename": "", "logo_width": 150, "logo_x": "right", "logo_y": "top", "logo_padding": 50
        }
    }

    if os.path.exists(RENDER_CONFIG_PATH):
        try:
            with open(RENDER_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)

            selected_config = None
            if isinstance(data, list):
                if target_channel_url:
                    target_clean = normalize_url(target_channel_url)
                    for cfg in data:
                        cfg_url = normalize_url(cfg.get("channel_url", ""))
                        if cfg_url and (cfg_url in target_clean or target_clean in cfg_url):
                            selected_config = cfg
                            break
                    if not selected_config: selected_config = data[0]
                else: selected_config = data[0]
            elif isinstance(data, dict):
                selected_config = data

            if selected_config:
                # [QUAN TRỌNG] Cập nhật thêm key text_content_settings
                keys_to_update = [
                    "title_settings",
                    "content_settings",
                    "assets",
                    "text_overlay_settings",
                    "text_content_settings"
                ]
                for key in keys_to_update:
                    if key in selected_config:
                        default_config[key].update(selected_config[key])
                if "channel_url" in selected_config:
                    default_config["channel_url"] = selected_config["channel_url"]
        except Exception as e:
            print(f"⚠️ Lỗi đọc config: {e}")
    return default_config

# ==============================================================================
# HÀM TẠO ẢNH TEXT (ĐÃ CẬP NHẬT SHADOW)
# ==============================================================================
def create_text_image(text, output_path, settings, width=1080, height=1920, font_dir_path=None):
    try:
        if not text: return None
        text = str(text).upper().strip()

        font_name = settings.get("font_filename", "arialbd.ttf")
        fixed_font_size = int(settings.get("font_size", 0))
        text_color = settings.get("text_color", "#FFFFFF")
        stroke_color = settings.get("stroke_color", "#000000")
        stroke_width = int(settings.get("stroke_width", 2))

        # [MỚI] Shadow settings
        shadow_color = settings.get("shadow_color", None)
        shadow_off_x = int(settings.get("shadow_offset_x", 3))
        shadow_off_y = int(settings.get("shadow_offset_y", 3))

        box_w_pct = float(settings.get("box_width_percentage", 0.8))
        box_y_start = float(settings.get("box_y_start", 0.68))
        box_y_end = float(settings.get("box_y_end", 0.90))
        align = settings.get("alignment", "center").lower()

        font_path = os.path.join(font_dir_path, font_name) if font_dir_path else font_name
        if not os.path.exists(font_path): font_path = "arialbd.ttf"

        max_text_width = int(width * box_w_pct)
        font_size = fixed_font_size if fixed_font_size > 0 else int(width / 20)

        try: font = ImageFont.truetype(font_path, font_size)
        except: font = ImageFont.load_default()

        avg_char_w = font.getlength("A")
        approx_chars = int(max_text_width / avg_char_w)
        wrapped_lines = textwrap.wrap(text, width=approx_chars)
        final_text = "\n".join(wrapped_lines)

        img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        bbox = draw.multiline_textbbox((0, 0), final_text, font=font, align=align, stroke_width=stroke_width)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        box_top_y = int(height * box_y_start)
        box_height = int(height * (box_y_end - box_y_start))
        y = box_top_y + (box_height - text_h) / 2

        if align == 'left': x = (width - max_text_width) / 2
        elif align == 'right': x = (width + max_text_width) / 2 - text_w
        else: x = (width - text_w) / 2

        # [MỚI] Vẽ Shadow trước (nếu có)
        if shadow_color:
            draw.multiline_text(
                (x + shadow_off_x, y + shadow_off_y),
                final_text,
                font=font,
                align=align,
                fill=shadow_color,
                stroke_width=stroke_width,  # <--- SỬA TẠI ĐÂY (dùng biến stroke_width thay vì số 0)
                stroke_fill=shadow_color    # <--- THÊM DÒNG NÀY (tô màu viền của bóng trùng màu bóng)
            )

        # Vẽ Text chính
        draw.multiline_text((x, y), final_text, font=font, align=align, fill=text_color, stroke_width=stroke_width, stroke_fill=stroke_color)
        img.save(output_path, "PNG")
        return output_path
    except Exception as e:
        print(f"⚠️ Lỗi tạo text image: {e}")
        return None

# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================
def convert_drive_link(url):
    if "drive.google.com" in url:
        match = re.search(r'/file/d/([a-zA-Z0-9_-]+)', url)
        if match: return f"https://drive.google.com/uc?export=download&id={match.group(1)}"
    return url

def download_or_copy_file(source, save_path):
    try:
        if not source: return False
        source = str(source).strip()
        if os.path.exists(source): shutil.copy2(source, save_path); return True
        if "drive.google.com" in source: source = convert_drive_link(source)
        if source.startswith("http"):
            ydl_opts = {'outtmpl': save_path, 'format': 'best[ext=mp4]/best', 'quiet': True, 'no_warnings': True}
            if os.path.exists(save_path): os.remove(save_path)
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl: ydl.download([source])
                if os.path.exists(save_path) and os.path.getsize(save_path) > 1000: return True
            except: pass
            try:
                res = requests.get(source, stream=True, timeout=30)
                if res.status_code == 200:
                    with open(save_path, 'wb') as f:
                        for chunk in res.iter_content(chunk_size=8192): f.write(chunk)
                    return os.path.exists(save_path)
            except: pass
    except: pass
    return False

def process_video_segment(source_clip, target_audio_duration, settings):
    s_start = float(settings.get("source_start", 0))
    s_end_raw = settings.get("source_end", "auto")
    zoom = float(settings.get("zoom_factor", 1.0))
    x_pos = settings.get("manual_x_offset", "center")
    y_pos = settings.get("manual_y_offset", "center")

    if str(x_pos).lstrip('-').isdigit(): x_pos = int(x_pos)
    if str(y_pos).lstrip('-').isdigit(): y_pos = int(y_pos)

    # [MỚI] Logic source_end: Auto, Số Dương, hoặc Số Âm (Cắt đuôi)
    if s_end_raw == "auto" or str(s_end_raw) == "0":
        s_end = source_clip.duration
    elif float(s_end_raw) < 0:
        # Nếu là số âm (VD: -5) => Lấy duration - 5
        s_end = source_clip.duration + float(s_end_raw)
    else:
        s_end = float(s_end_raw)

    # Logic: Nếu s_start âm (VD: -5) => Bắt đầu từ 5s cuối
    if s_start < 0: s_start = source_clip.duration + s_start

    # Validate tránh lỗi
    if s_start >= source_clip.duration: s_start = 0
    if s_end <= s_start: s_end = source_clip.duration

    raw_segment = source_clip.subclip(s_start, s_end)

    if raw_segment.duration < target_audio_duration:
        try:
            reversed_segment = raw_segment.fx(vfx.time_mirror)
            processed_segment = concatenate_videoclips([raw_segment, reversed_segment]).without_audio().fx(vfx.loop, duration=target_audio_duration)
        except:
            processed_segment = raw_segment.without_audio().fx(vfx.loop, duration=target_audio_duration)
    else:
        processed_segment = raw_segment.without_audio().subclip(0, target_audio_duration)

    return processed_segment.resize(zoom).set_position((x_pos, y_pos))

# ==================================================================================
# MAIN REMIX FUNCTION (FINAL - 2 TEXT, 2 FRAME, SHADOW)
# ==================================================================================
def create_video_from_source_video(
        audio_url, source_video_url, resolution_tuple, output_filename="video_remix.mp4",

        # --- ASSETS THỦ CÔNG ---
        title_frame_path=None,   # Frame Đoạn 1
        content_frame_path=None, # Frame Đoạn 2

        # --- TEXT ---
        title_tiktok=None,    # Text Đoạn 1 (Intro)
        content_text=None,    # [MỚI] Text Đoạn 2 (Content)

        # --- THAM SỐ KHÁC ---
        cover_image_path=None, text_overlay_path=None, logo_path=None, remix_type="Nhiều thoại",
        title_audio_url=None, script_url=None, row_index=None, target_channel_url=None
):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_asset_dir = os.path.join(TEMP_REMIX_DIR, timestamp)
    os.makedirs(temp_asset_dir, exist_ok=True)

    status_text = st.empty()
    status_text.info(f"📂 [Remix] Đang xử lý dòng {row_index}...")

    # 1. LOAD CONFIG
    if not target_channel_url and script_url: target_channel_url = script_url
    config = load_render_config(target_channel_url)

    ASSETS_CFG = config["assets"]

    # [QUAN TRỌNG] Tách config text 1 và text 2
    TEXT_INTRO_CFG = config["text_overlay_settings"]
    TEXT_CONTENT_CFG = config.get("text_content_settings", TEXT_INTRO_CFG)

    # --- CHUẨN BỊ PATHS (Ưu tiên tham số truyền vào > Config) ---
    # Frame 1
    t_frame_name = ASSETS_CFG.get("title_frame_filename", "")
    REAL_TITLE_FRAME = title_frame_path
    if not REAL_TITLE_FRAME and t_frame_name: REAL_TITLE_FRAME = os.path.join(FRAME_DIR, t_frame_name)

    # Frame 2
    c_frame_name = ASSETS_CFG.get("content_frame_filename", "")
    REAL_CONTENT_FRAME = content_frame_path
    if not REAL_CONTENT_FRAME and c_frame_name: REAL_CONTENT_FRAME = os.path.join(FRAME_DIR, c_frame_name)

    # Logo
    logo_name = ASSETS_CFG.get("logo_filename", "")
    REAL_LOGO_PATH = logo_path
    if not REAL_LOGO_PATH and logo_name: REAL_LOGO_PATH = os.path.join(LOGO_DIR, logo_name)

    final_video_obj = None
    clips_to_close = []

    try:
        def_w, def_h = 1080, 1920

        # --- TẢI FILE ---
        audio_clips = []

        # Audio 1: Title
        if title_audio_url:
            t_path = os.path.join(temp_asset_dir, "title.mp3")
            if download_or_copy_file(title_audio_url, t_path):
                t_clip = AudioFileClip(t_path)
                audio_clips.append(t_clip); clips_to_close.append(t_clip)

        # Audio 2: Content
        c_path = os.path.join(temp_asset_dir, "content.mp3")
        if not download_or_copy_file(audio_url, c_path): raise Exception("❌ Lỗi: Thiếu Content Audio")
        c_clip = AudioFileClip(c_path)
        audio_clips.append(c_clip); clips_to_close.append(c_clip)

        # Video Gốc
        local_video_path = os.path.join(temp_asset_dir, "bg_video.mp4")
        if not download_or_copy_file(source_video_url, local_video_path): raise Exception("❌ Lỗi: Thiếu Video Gốc")
        source_clip = VideoFileClip(local_video_path)
        clips_to_close.append(source_clip)

        # --- XỬ LÝ SEGMENTS ---
        final_segments = []

        # =========================================================
        # ĐOẠN 1: INTRO (Chỉ chạy khi có audio title)
        # =========================================================
        if len(audio_clips) > 1:
            dur_title = audio_clips[0].duration

            # 1. Video Nền (Zoom/Cắt theo title_settings)
            vid_title = process_video_segment(source_clip, dur_title, config["title_settings"])
            layers_title = [vid_title]

            # 2. Frame Intro
            if REAL_TITLE_FRAME and os.path.exists(REAL_TITLE_FRAME):
                layers_title.append(ImageClip(REAL_TITLE_FRAME, transparent=True).set_duration(dur_title).set_position("center"))

            # 3. TEXT INTRO (Dùng text_overlay_settings)
            txt_intro_str = title_tiktok if title_tiktok else (os.path.splitext(os.path.basename(source_video_url))[0] if source_video_url else "")
            txt_intro_str = txt_intro_str.replace("_", " ").strip()

            if txt_intro_str:
                path_txt_1 = os.path.join(temp_asset_dir, "txt_intro.png")
                # Dùng TEXT_INTRO_CFG
                if create_text_image(txt_intro_str, path_txt_1, TEXT_INTRO_CFG, width=def_w, height=def_h, font_dir_path=FONT_DIR):
                    layers_title.append(ImageClip(path_txt_1, transparent=True).set_duration(dur_title).set_position("center"))

            # Gói lại đoạn Intro
            comp_title = CompositeVideoClip(layers_title, size=(def_w, def_h)).set_duration(dur_title).set_audio(audio_clips[0])
            final_segments.append(comp_title)
            clips_to_close.append(comp_title)

        # =========================================================
        # ĐOẠN 2: CONTENT (Luôn chạy)
        # =========================================================
        dur_content = audio_clips[-1].duration

        # 1. Video Nền (Zoom/Cắt theo content_settings)
        vid_content = process_video_segment(source_clip, dur_content, config["content_settings"])
        layers_content = [vid_content]

        # 2. Frame Content
        if REAL_CONTENT_FRAME and os.path.exists(REAL_CONTENT_FRAME):
            layers_content.append(ImageClip(REAL_CONTENT_FRAME, transparent=True).set_duration(dur_content).set_position("center"))
        elif REAL_TITLE_FRAME and os.path.exists(REAL_TITLE_FRAME):
            layers_content.append(ImageClip(REAL_TITLE_FRAME, transparent=True).set_duration(dur_content).set_position("center"))

        # 3. [MỚI] TEXT CONTENT (Dùng text_content_settings)
        # Nếu truyền content_text thì dùng, nếu không thì dùng lại title (tùy chọn)
        txt_content_str = content_text

        if txt_content_str:
            path_txt_2 = os.path.join(temp_asset_dir, "txt_content.png")
            # Dùng TEXT_CONTENT_CFG (vị trí khác, font khác)
            if create_text_image(txt_content_str, path_txt_2, TEXT_CONTENT_CFG, width=def_w, height=def_h, font_dir_path=FONT_DIR):
                layers_content.append(ImageClip(path_txt_2, transparent=True).set_duration(dur_content).set_position("center"))

        # Gói lại đoạn Content
        comp_content = CompositeVideoClip(layers_content, size=(def_w, def_h)).set_duration(dur_content).set_audio(audio_clips[-1])
        final_segments.append(comp_content)
        clips_to_close.append(comp_content)

        # =========================================================
        # GHÉP VÀ RENDER
        # =========================================================
        final_timeline_video = concatenate_videoclips(final_segments)
        target_duration = final_timeline_video.duration
        final_layers = [final_timeline_video]

        # Logo (Overlay lên tất cả)
        logo_w = int(ASSETS_CFG.get("logo_width", 0))
        if REAL_LOGO_PATH and os.path.exists(REAL_LOGO_PATH) and logo_w > 0:
            logo_clip = ImageClip(REAL_LOGO_PATH, transparent=True).set_duration(target_duration).resize(width=logo_w)

            lx, ly = ASSETS_CFG.get("logo_x", "right"), ASSETS_CFG.get("logo_y", "top")
            pos_params = {}
            if str(lx).lstrip('-').isdigit(): pos_params['x'] = int(lx)
            if str(ly).lstrip('-').isdigit(): pos_params['y'] = int(ly)

            if not pos_params:
                logo_clip = logo_clip.set_position((lx, ly))
                if lx != "center" and ly != "center":
                    pad = int(ASSETS_CFG.get("logo_padding", 50))
                    logo_clip = logo_clip.margin(right=pad, top=pad, left=pad, bottom=pad, opacity=0)
            else:
                logo_clip = logo_clip.set_position((pos_params.get('x', lx), pos_params.get('y', ly)))

            final_layers.append(logo_clip)

        status_text.info(f"🚀 Đang Render Video ({round(target_duration)}s)...")
        final_video_obj = CompositeVideoClip(final_layers, size=(def_w, def_h)).set_duration(target_duration)

        final_output_path = os.path.join(TARGET_VIDEO_FOLDER, output_filename)
        final_video_obj.write_videofile(
            final_output_path, fps=30, codec='libx264', audio_codec='aac', preset='ultrafast', threads=4, logger=None
        )

        status_text.success(f"✅ Xong: {final_output_path}")

        # if row_index and script_url:
        #     link = upload_video_to_tiktok(final_output_path, title_tiktok or "Remix Video")
        #     if link: update_tiktok_info(script_url, row_index, link_tiktok=link)

        return final_output_path

    except Exception as e:
        status_text.error(f"❌ Lỗi Remix: {e}")
        import traceback; traceback.print_exc()
        raise e
    # finally:
    #     for c in clips_to_close:
    #         try: c.close()
    #         except: pass
    #     if final_video_obj:
    #         try: final_video_obj.close()
    #         except: pass
    #     gc.collect()
    #     if os.path.exists(temp_asset_dir):
    #         try: shutil.rmtree(temp_asset_dir, ignore_errors=True)
    #         except: pass
    #
