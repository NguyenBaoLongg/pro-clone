import os
import requests
import shutil
import gc
from datetime import datetime
from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip, vfx, concatenate_audioclips, concatenate_videoclips
import streamlit as st
from config.settings import IMAGE_ROOT_DIR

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
        if not source: return False # [FIX] Nếu source None thì return False ngay
        if source.startswith("http"):
            res = requests.get(source, headers=DOWNLOAD_HEADERS, stream=True, timeout=20, allow_redirects=True)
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
        print(f"⚠️ Lỗi tải file: {e}")
        return False

def create_video_from_source_video(audio_url, source_video_url, resolution_tuple, output_filename="video_remix.mp4", cover_image_path=None, text_overlay_path=None, logo_path=None, remix_type="Nhiều thoại", title_audio_url=None):
    # 1. Tạo folder tạm
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    temp_asset_dir = os.path.join(IMAGE_ROOT_DIR, timestamp)
    if not os.path.exists(temp_asset_dir): os.makedirs(temp_asset_dir)

    status_text = st.empty()
    status_text.info(f"📂 [Remix - {remix_type}] Đang khởi tạo tài nguyên...")

    # Khai báo biến để cleanup
    final_video = None
    final_video_visual = None
    final_audio_clip = None
    audio_clips_list = []
    video_clips_list = []
    background_clip = None
    original_clip = None

    # Các biến thời lượng hiển thị Layer
    text_display_duration = 0
    frame_display_duration = 0

    try:
        # Tải Video Nền Gốc
        local_video_path = os.path.join(temp_asset_dir, "bg_video.mp4")
        if not download_or_copy_file(source_video_url, local_video_path): raise Exception("Lỗi tải Video nền")

        original_clip = VideoFileClip(local_video_path)
        w, h = resolution_tuple

        # ========================================================
        # LOGIC 1: NHIỀU THOẠI (Bắt buộc Content Audio)
        # ========================================================
        if remix_type == "Nhiều thoại":
            status_text.info("🔊 Đang xử lý Audio và lặp Video...")

            # --- Xử lý Audio ---
            # 1. Title Audio (Optional)
            if title_audio_url:
                local_title_path = os.path.join(temp_asset_dir, "title_audio.mp3")
                if download_or_copy_file(title_audio_url, local_title_path):
                    audio_clips_list.append(AudioFileClip(local_title_path))

            # 2. Content Audio (Bắt buộc ở chế độ này)
            if not audio_url: raise Exception("Chế độ 'Nhiều thoại' yêu cầu Voice Kịch bản!")

            local_content_path = os.path.join(temp_asset_dir, "content_audio.mp3")
            if not download_or_copy_file(audio_url, local_content_path): raise Exception("Lỗi tải Content Audio")
            audio_clips_list.append(AudioFileClip(local_content_path))

            # Ghép Audio
            if len(audio_clips_list) > 1: final_audio_clip = concatenate_audioclips(audio_clips_list)
            else: final_audio_clip = audio_clips_list[0]

            target_duration = final_audio_clip.duration
            text_display_duration = target_duration
            frame_display_duration = target_duration

            # --- Xử lý Video ---
            if original_clip.duration < target_duration:
                original_clip = original_clip.without_audio()
                background_clip = original_clip.fx(vfx.loop, duration=target_duration)
            else:
                background_clip = original_clip.subclip(0, target_duration)

            background_clip = background_clip.resize(newsize=(w, h)).without_audio()
            background_clip = background_clip.set_audio(final_audio_clip)

        # ========================================================
        # LOGIC 2: ÍT THOẠI (Bắt buộc Title Audio, Content Audio không cần)
        # ========================================================
        else:
            status_text.info("🎬 Đang xử lý chế độ Ít thoại (Intro + Full Video)...")

            if not title_audio_url:
                raise Exception("⚠️ Chế độ này cần có Voice Title (Cột D) để làm Intro!")

            # --- PHẦN 1: INTRO (Title Audio + Video Loop mute) ---
            local_title_path = os.path.join(temp_asset_dir, "title_audio_remix.mp3")
            if not download_or_copy_file(title_audio_url, local_title_path): raise Exception("Lỗi tải Title Audio")

            title_audio_clip = AudioFileClip(local_title_path)
            audio_clips_list.append(title_audio_clip)
            intro_duration = title_audio_clip.duration

            # [LOGIC LAYER] Ít thoại -> Chỉ hiện ở Intro
            text_display_duration = intro_duration
            frame_display_duration = intro_duration

            # Tạo hình ảnh Intro (Cắt 5s đầu, loop lại, tắt tiếng)
            sample_duration = min(original_clip.duration, 5)
            intro_visual = original_clip.subclip(0, sample_duration).without_audio()
            intro_visual = intro_visual.fx(vfx.loop, duration=intro_duration)
            intro_visual = intro_visual.resize(newsize=(w, h))

            # Gán Audio Title vào Intro
            intro_clip = intro_visual.set_audio(title_audio_clip)
            video_clips_list.append(intro_clip)

            # --- PHẦN 2: MAIN (Full Video Gốc + Audio Gốc) ---
            # Resize video gốc, giữ nguyên Audio gốc
            main_clip = original_clip.resize(newsize=(w, h))
            video_clips_list.append(main_clip)

            # --- NỐI VIDEO ---
            background_clip = concatenate_videoclips(video_clips_list)
            target_duration = background_clip.duration

            # ========================================================
        # 4. LỚP PHỦ (Overlay)
        # ========================================================
        layers = [background_clip]

        # A. FRAME
        if cover_image_path and os.path.exists(cover_image_path):
            layers.append(ImageClip(cover_image_path, transparent=True)
                          .set_duration(frame_display_duration)
                          .resize(newsize=(w, h))
                          .set_position(("center","center")))

        # B. TEXT TITLE
        if text_overlay_path and os.path.exists(text_overlay_path):
            layers.append(ImageClip(text_overlay_path, transparent=True)
                          .set_duration(text_display_duration)
                          .resize(newsize=(w, h))
                          .set_position(("center","center")))

        # C. LOGO (Luôn hiện full)
        if logo_path and os.path.exists(logo_path):
            layers.append(ImageClip(logo_path, transparent=True)
                          .set_duration(target_duration)
                          .resize(newsize=(w, h))
                          .set_position(("center","center")))

        # ========================================================
        # 5. RENDER
        # ========================================================
        status_text.info(f"🚀 [Remix] Đang Render Video ({round(target_duration)}s)...")

        final_video = CompositeVideoClip(layers)
        final_video = final_video.set_duration(target_duration)

        final_output_path = os.path.join(TARGET_VIDEO_FOLDER, output_filename)

        final_video.write_videofile(
            final_output_path, fps=24, codec='libx264', audio_codec='aac',
            preset='ultrafast', ffmpeg_params=["-crf", "28"], threads=4, verbose=False, logger=None
        )

        status_text.success(f"✅ Xong! Lưu tại: {final_output_path}")
        return final_output_path

    except Exception as e:
        status_text.error(f"Lỗi Remix: {e}")
        raise e

    finally:
        # === DỌN DẸP BỘ NHỚ ===
        try:
            for clip in audio_clips_list:
                try: clip.close()
                except: pass

            for clip in video_clips_list:
                try: clip.close()
                except: pass

            if final_audio_clip:
                try: final_audio_clip.close()
                except: pass

            if final_video:
                try: final_video.close()
                except: pass

            if final_video_visual:
                try: final_video_visual.close()
                except: pass

            if background_clip:
                try: background_clip.close()
                except: pass

            if original_clip:
                try: original_clip.close()
                except: pass

            gc.collect()

            # 1. Xóa folder tạm (chứa video/audio tải về)
            if os.path.exists(temp_asset_dir):
                shutil.rmtree(temp_asset_dir)
                print(f"🗑️ Đã xóa folder tạm: {temp_asset_dir}")

            # 2. Xóa file Text Layer
            if text_overlay_path and os.path.exists(text_overlay_path):
                os.remove(text_overlay_path)
                print(f"🗑️ Đã xóa Text Layer: {text_overlay_path}")

        except Exception as e:
            print(f"⚠️ Cảnh báo dọn dẹp: {e}")