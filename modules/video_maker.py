import os
import requests
import shutil
import random
from datetime import datetime
from moviepy.editor import AudioFileClip, ImageClip, concatenate_videoclips, CompositeVideoClip, vfx, concatenate_audioclips
import streamlit as st
from config.settings import IMAGE_ROOT_DIR
from PIL import Image, ImageFilter, ImageOps
import numpy as np

# === CẤU HÌNH ===
TARGET_VIDEO_FOLDER = os.path.join(os.path.expanduser("~"), "Videos")
if not os.path.exists(TARGET_VIDEO_FOLDER):
    try: os.makedirs(TARGET_VIDEO_FOLDER)
    except: TARGET_VIDEO_FOLDER = os.getcwd()

DOWNLOAD_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.google.com/"
}

def download_or_copy_file(source, save_path):
    try:
        if not source: return False
        if source.startswith("http"):
            res = requests.get(source, headers=DOWNLOAD_HEADERS, stream=True, timeout=10, allow_redirects=True)
            res.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in res.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        else:
            if os.path.exists(source):
                shutil.copy2(source, save_path)
                return True
            return False
    except Exception as e:
        print(f"⚠️ Lỗi tải file {source}: {e}")
        return False

# [HÀM TẠO SLIDE] Thu nhỏ vừa khung + Zoom In/Out từng hình
def create_slide_with_effect(image_path, duration, target_res):
    w_target, h_target = target_res

    pil_img = Image.open(image_path).convert("RGB")
    img_w, img_h = pil_img.size

    # 1. BACKGROUND BLUR (Full màn hình)
    bg_img = ImageOps.fit(pil_img, (w_target, h_target), method=Image.LANCZOS)
    bg_img = bg_img.filter(ImageFilter.GaussianBlur(radius=50))
    bg_clip = ImageClip(np.array(bg_img)).set_duration(duration)

    # 2. FOREGROUND (Ảnh chính)
    # Resize sao cho Chiều Rộng ảnh = Chiều Rộng khung hình
    scale_factor = w_target / img_w
    new_w = w_target
    new_h = int(img_h * scale_factor)

    # Nếu ảnh quá dẹt (panorama ngang) làm chiều cao quá bé -> Tăng kích thước lên
    if new_h < h_target * 0.6: # Đảm bảo cao ít nhất 60% khung hình
        scale_factor = (h_target * 0.6) / img_h
        new_h = int(h_target * 0.6)
        new_w = int(img_w * scale_factor)

    # Chừa lề 5% để đẹp hơn
    final_w = int(new_w * 0.95)
    final_h = int(new_h * 0.95)

    fg_img_resized = pil_img.resize((final_w, final_h), Image.LANCZOS)
    fg_clip = ImageClip(np.array(fg_img_resized)).set_duration(duration).set_position("center")

    # 3. HIỆU ỨNG ZOOM (IN/OUT) CHO TỪNG HÌNH
    # Tốc độ zoom chậm: 0.02 (2%)
    zoom_speed = 0.02
    zoom_mode = random.choice(['in', 'out'])

    if zoom_mode == 'in':
        # Zoom In: Từ 1.0 -> 1.0 + (speed * t)
        fg_clip = fg_clip.resize(lambda t: 1 + (zoom_speed/duration) * t)
    else:
        # Zoom Out: Từ to -> nhỏ
        # start = 1.05, end = 1.0
        start_zoom = 1 + zoom_speed
        fg_clip = fg_clip.resize(lambda t: start_zoom - (zoom_speed/duration) * t)

    return CompositeVideoClip([bg_clip, fg_clip], size=target_res).set_duration(duration)

def create_video_from_scraped_data(audio_url, image_list, resolution_tuple, output_filename="video.mp4", cover_image_path=None, text_overlay_path=None, logo_path=None, title_audio_url=None):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_asset_dir = os.path.join(IMAGE_ROOT_DIR, timestamp)
    if not os.path.exists(temp_asset_dir): os.makedirs(temp_asset_dir)

    status_text = st.empty()
    status_text.info(f"📂 Đang chuẩn bị dữ liệu...")

    final_video = None
    clip_title_audio = None
    clip_content_audio = None
    final_audio = None

    intro_video_part = None
    main_video_part = None
    clips_to_close = []

    try:
        # --- 1. XỬ LÝ AUDIO ---
        audio_paths = []

        # A. Voice Title
        if title_audio_url:
            path_title = os.path.join(temp_asset_dir, "title.mp3")
            if download_or_copy_file(title_audio_url, path_title):
                clip_title_audio = AudioFileClip(path_title)
                clips_to_close.append(clip_title_audio)
                audio_paths.append(clip_title_audio)

        # B. Voice Content
        path_content = os.path.join(temp_asset_dir, "content.mp3")
        if not download_or_copy_file(audio_url, path_content):
            raise Exception("Không tải được Voice Kịch bản.")

        clip_content_audio = AudioFileClip(path_content)
        clips_to_close.append(clip_content_audio)
        audio_paths.append(clip_content_audio)

        # C. Ghép Audio (Title + Content)
        if len(audio_paths) > 1:
            final_audio = concatenate_audioclips(audio_paths)
        else:
            final_audio = clip_content_audio

        # --- 2. TẢI ẢNH ---
        status_text.info(f"⚡ Đang tải ảnh...")
        local_img_paths = []
        for i, source in enumerate(image_list):
            source = source.strip()
            if not source: continue
            save_path = os.path.join(temp_asset_dir, f"img_{i}.jpg")
            if download_or_copy_file(source, save_path):
                if os.path.exists(save_path) and os.path.getsize(save_path) > 500:
                    local_img_paths.append(save_path)

        if not local_img_paths: raise Exception("Không có ảnh hợp lệ.")
        if len(local_img_paths) == 1: local_img_paths.append(local_img_paths[0]) # Duplicate nếu chỉ có 1 ảnh

        w, h = resolution_tuple

        # --- 3. TẠO VIDEO (LOGIC TÁCH ĐOẠN) ---

        # === TRƯỜNG HỢP CÓ VOICE TITLE ===
        if clip_title_audio:
            status_text.info(f"✨ Đang tạo Intro (Voice Title)...")

            # --- PHẦN 1: INTRO (Ảnh 1 + Voice Title) ---
            dur_intro = clip_title_audio.duration
            img_intro = local_img_paths[0] # Ảnh đầu tiên

            # Tạo slide Intro
            intro_base = create_slide_with_effect(img_intro, dur_intro, resolution_tuple)
            clips_to_close.append(intro_base)

            # Thêm Frame & Text cho Intro
            intro_layers = [intro_base]
            if cover_image_path and os.path.exists(cover_image_path):
                frame_clip = ImageClip(cover_image_path, transparent=True).set_duration(dur_intro).resize(newsize=(w, h)).set_position(("center", "center"))
                intro_layers.append(frame_clip)
            if text_overlay_path and os.path.exists(text_overlay_path):
                text_clip = ImageClip(text_overlay_path, transparent=True).set_duration(dur_intro).resize(newsize=(w, h)).set_position(("center", "center"))
                intro_layers.append(text_clip)

            intro_video_part = CompositeVideoClip(intro_layers).set_duration(dur_intro)
            clips_to_close.append(intro_video_part)

            # --- PHẦN 2: MAIN (Ảnh 2 trở đi + Voice Content) ---
            status_text.info(f"✨ Đang tạo Nội dung chính (Voice Content)...")
            dur_main = clip_content_audio.duration
            imgs_main = local_img_paths[1:] # Bắt đầu từ ảnh thứ 2

            # Nếu ít ảnh quá (chỉ có 1 ảnh gốc), thì dùng lại ảnh đó cho phần main
            if not imgs_main: imgs_main = [local_img_paths[0]]

            slide_duration = dur_main / len(imgs_main)
            main_clips = []

            for img_p in imgs_main:
                try:
                    # Tạo hiệu ứng Zoom In/Out cho từng ảnh
                    sl = create_slide_with_effect(img_p, slide_duration, resolution_tuple)
                    main_clips.append(sl)
                    clips_to_close.append(sl)
                except: pass

            main_video_part = concatenate_videoclips(main_clips, method="compose").set_duration(dur_main)
            clips_to_close.append(main_video_part)

            # Nối Intro + Main
            visual_combined = concatenate_videoclips([intro_video_part, main_video_part], method="compose")

        # === TRƯỜNG HỢP KHÔNG CÓ VOICE TITLE ===
        else:
            status_text.info(f"✨ Đang tạo Video (Full Content)...")
            total_dur = final_audio.duration
            slide_duration = total_dur / len(local_img_paths)
            clips = []
            for img_p in local_img_paths:
                sl = create_slide_with_effect(img_p, slide_duration, resolution_tuple)
                clips.append(sl)
                clips_to_close.append(sl)

            visual_combined = concatenate_videoclips(clips, method="compose").set_duration(total_dur)

            # Overlay Full (vì không có Intro riêng)
            layers_full = [visual_combined]
            if cover_image_path and os.path.exists(cover_image_path):
                layers_full.append(ImageClip(cover_image_path, transparent=True).set_duration(total_dur).resize(newsize=(w, h)).set_position(("center", "center")))
            if text_overlay_path and os.path.exists(text_overlay_path):
                layers_full.append(ImageClip(text_overlay_path, transparent=True).set_duration(total_dur).resize(newsize=(w, h)).set_position(("center", "center")))

            visual_combined = CompositeVideoClip(layers_full).set_duration(total_dur)

        # 4. LOGO (Global - Hiện xuyên suốt video)
        final_layers = [visual_combined]
        total_duration = final_audio.duration

        if logo_path and os.path.exists(logo_path):
            logo_clip = ImageClip(logo_path, transparent=True).set_duration(total_duration).resize(newsize=(w, h)).set_position(("center", "center"))
            final_layers.append(logo_clip)

        final_video_visual = CompositeVideoClip(final_layers).set_duration(total_duration)
        final_video = final_video_visual.set_audio(final_audio)

        # 5. RENDER
        final_output_path = os.path.join(TARGET_VIDEO_FOLDER, output_filename)
        status_text.info(f"🚀 Đang Render ({round(total_duration)}s)...")

        final_video.write_videofile(
            final_output_path,
            fps=24,
            codec='libx264',
            audio_codec='aac',
            preset='ultrafast',
            ffmpeg_params=["-crf", "28"],
            threads=4,
            verbose=False,
            logger=None
        )

        status_text.success(f"✅ Xong! Video lưu tại: {final_output_path}")
        return final_output_path

    except Exception as e:
        status_text.error(f"Lỗi: {e}")
        raise e

    finally:
        try:
            for c in clips_to_close:
                try: c.close()
                except: pass
            if final_video: final_video.close()
            if final_audio: final_audio.close()
        except: pass

        try:
            if os.path.exists(temp_asset_dir):
                shutil.rmtree(temp_asset_dir)
        except: pass