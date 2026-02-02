import os
import requests
import shutil
import json
import ffmpeg
import random
import logging
import textwrap
from datetime import datetime

# ==============================================================================
# 0. SETUP MÔI TRƯỜNG
# ==============================================================================
if "FONTCONFIG_FILE" in os.environ: del os.environ["FONTCONFIG_FILE"]
if "FONTCONFIG_PATH" in os.environ: del os.environ["FONTCONFIG_PATH"]

try:
    import streamlit as st
except ImportError:
    class MockSt:
        def info(self, msg): print(f"[INFO] {msg}")
        def error(self, msg): print(f"[ERROR] {msg}")
        def success(self, msg): print(f"[SUCCESS] {msg}")
    st = MockSt()

logging.getLogger('streamlit').setLevel(logging.ERROR)

# ==============================================================================
# 1. CẤU HÌNH ĐƯỜNG DẪN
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
# 2. CÁC HÀM HỖ TRỢ (UTILS)
# ==============================================================================
def download_or_copy_file(source, save_path):
    try:
        if not source: return False
        source = str(source).strip()
        if os.path.exists(source):
            shutil.copy2(source, save_path)
            return True
        print(f"🌐 Downloading: {source}")
        res = requests.get(source, stream=True, timeout=30)
        if res.status_code == 200:
            with open(save_path, 'wb') as f:
                for chunk in res.iter_content(chunk_size=8192): f.write(chunk)
            return True
    except Exception as e:
        print(f"⚠️ Load Error: {e}")
    return False

def get_audio_duration(audio_path):
    try:
        probe = ffmpeg.probe(audio_path)
        return float(probe['format']['duration'])
    except: return 10.0

# --- HÀM WRAP TEXT MỚI (TRẢ VỀ LIST CÁC DÒNG) ---
def wrap_text_ffmpeg(text, font_size, max_width_px):
    """
    Trả về một danh sách các dòng (list of strings) đã được wrap.
    Giúp tránh lỗi font không hiển thị được ký tự xuống dòng \n.
    """
    if not text: return []
    # Hệ số ước lượng: 1 ký tự rộng khoảng 0.55 * font_size (Arial/Inter Bold)
    avg_char_width = font_size * 0.55
    if avg_char_width <= 0: avg_char_width = 10

    max_chars_per_line = int(max_width_px / avg_char_width)
    if max_chars_per_line < 1: max_chars_per_line = 1

    # Trả về list các dòng text
    return textwrap.wrap(text, width=max_chars_per_line)

def normalize_url(url):
    """Chuẩn hóa URL để so sánh chính xác"""
    if not url: return ""
    return str(url).lower().replace("https://", "").replace("http://", "").replace("www.", "").strip().rstrip('/')

def load_render_config(target_channel_url=None):
    # Cấu hình mặc định (Chỉ dùng khi KHÔNG tìm thấy file JSON)
    default_config = {
        "channel_url": "Default",
        "title_settings": {"source_start": 0, "zoom_factor": 1.4, "manual_x_offset": "center", "manual_y_offset": "center"},
        "content_settings": {"source_start": 5.0, "zoom_factor": 1.1, "manual_x_offset": 0, "manual_y_offset": 0},
        "text_overlay_settings": {"font_filename": "arialbd.ttf", "font_size": 60, "text_color": "#FFFFFF", "stroke_width": 2, "box_width_percentage": 0.85, "box_y_start": 0.70},
        "text_content_settings": {"font_filename": "arialbd.ttf", "font_size": 35, "text_color": "#FFFFFF", "stroke_width": 2, "box_width_percentage": 0.85, "box_y_start": 0.15},
        "assets": {"logo_width": 150}
    }

    print(f"\n🔍 Đang tìm Config cho kênh: {target_channel_url}")

    if os.path.exists(RENDER_CONFIG_PATH):
        try:
            with open(RENDER_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)

            selected_config = None
            found_name = "Default (First Item)"

            if isinstance(data, list):
                if target_channel_url:
                    target_clean = normalize_url(target_channel_url)
                    for cfg in data:
                        cfg_url = normalize_url(cfg.get("channel_url", ""))
                        # So sánh chuỗi linh hoạt
                        if cfg_url and (cfg_url in target_clean or target_clean in cfg_url):
                            selected_config = cfg
                            found_name = cfg.get("channel_url")
                            break

                    # QUAN TRỌNG: Nếu không tìm thấy URL khớp, lấy cái đầu tiên trong list
                    if not selected_config and len(data) > 0:
                        print(f"⚠️ Không tìm thấy URL khớp. Sử dụng config đầu tiên trong danh sách.")
                        selected_config = data[0]
                        found_name = selected_config.get("channel_url", "First Item")
                elif len(data) > 0:
                    selected_config = data[0]

            elif isinstance(data, dict):
                selected_config = data
                found_name = "Single Config"

            if selected_config:
                # Merge config tìm được vào default
                keys_to_update = ["title_settings", "content_settings", "assets", "text_overlay_settings", "text_content_settings"]
                for key in keys_to_update:
                    if key in selected_config:
                        default_config[key].update(selected_config[key])

                print("="*40)
                print(f"✅ ĐÃ LOAD CONFIG: {found_name}")
                print("="*40)
            else:
                print("⚠️ File JSON rỗng hoặc sai định dạng.")

        except Exception as e:
            print(f"⚠️ Lỗi đọc file JSON config: {e}")
    else:
        print(f"⚠️ Không tìm thấy file config tại: {RENDER_CONFIG_PATH}")

    return default_config

# ==============================================================================
# 3. CORE RENDER (ĐÃ CẬP NHẬT VẼ NHIỀU DÒNG - FIX LỖI KÝ TỰ LẠ)
# ==============================================================================
# ==============================================================================
# 3. CORE RENDER (ĐÃ SỬA LOGIC LOOP SEGMENT)
# ==============================================================================
def render_segment_to_file(video_filename, audio_filename, output_filename, settings, text_settings, text_content, frame_filename, temp_dir):
    print(f"   ⚙️ Rendering: {output_filename}")
    duration = get_audio_duration(audio_filename)

    # --- FONT ---
    font_file_clean = "font.ttf"
    if not os.path.exists(font_file_clean):
        font_file_clean = "C\\:/Windows/Fonts/arial.ttf"

    # --- Params Cắt & Zoom ---
    s_start = float(settings.get("source_start", 0))
    raw_end = settings.get("source_end", "auto") # Lấy thêm tham số source_end

    zoom = float(settings.get("zoom_factor", 1.0))
    speed = random.uniform(1.02, 1.05)

    target_w = 1080
    scaled_w = int(target_w * zoom)
    if scaled_w % 2 != 0: scaled_w += 1

    # --- 1. Input (BỎ stream_loop=-1 ở đây) ---
    # Ta không loop ngay từ đầu mà sẽ loop sau khi cắt
    v_in = ffmpeg.input(video_filename)
    a_in = ffmpeg.input(audio_filename)

    # --- 2. Xử lý Cắt (Trim) ---
    # Logic: Cắt đúng đoạn yêu cầu -> Reset thời gian về 0 -> Loop đoạn đó

    if raw_end != "auto" and raw_end is not None:
        # Trường hợp 1: Cắt có điểm đầu và điểm cuối (Ví dụ: 2s - 7s)
        s_end = float(raw_end)
        v = v_in.filter('trim', start=s_start, end=s_end)
    else:
        # Trường hợp 2: Cắt từ điểm đầu đến hết video (Ví dụ: 9s - End)
        v = v_in.filter('trim', start=s_start)

    # --- 3. Reset Timestamp & Loop Segment ---
    v = v.filter('setpts', 'PTS-STARTPTS') # Đưa đoạn cắt về giây thứ 0

    # Filter 'loop': lặp lại đoạn video đã cắt vô hạn lần
    # loop=-1: Vô hạn
    # size=32767: Bộ nhớ đệm khung hình (đủ lớn cho các đoạn video ngắn viral)
    # start=0: Lặp lại từ đầu đoạn cắt
    v = v.filter('loop', loop=-1, size=32767, start=0)

    # --- 4. Các hiệu ứng hình ảnh (Zoom, Speed, Noise...) ---
    v = v.filter('setpts', f'PTS/{speed}') \
        .filter('scale', width=scaled_w, height=-2) \
        .filter('eq', contrast=1.05) \
        .filter('noise', alls=5, allf='t+u')

    # --- 5. Tạo Nền & Overlay ---
    # Tạo nền đen dài bằng Audio (để đảm bảo video dừng khi hết audio)
    bg = ffmpeg.input(f'color=c=black:s=1080x1920:d={duration}', f='lavfi')

    raw_x = settings.get("manual_x_offset", "center")
    raw_y = settings.get("manual_y_offset", "center")
    x_expr = '(W-w)/2' if str(raw_x) == 'center' else f'(W-w)/2 + {raw_x}'
    y_expr = '(H-h)/2' if str(raw_y) == 'center' else f'(H-h)/2 + {raw_y}'

    # Layer 1: Nền đen + Video (dùng shortest=1 để cắt theo cái nào ngắn nhất - ở đây là bg/audio)
    v = ffmpeg.overlay(bg, v, x=x_expr, y=y_expr, shortest=1)

    # --- 6. Overlay Khung (Frame) ---
    if frame_filename and os.path.exists(frame_filename):
        print(f"      🖼️ Overlay Frame: {frame_filename}")
        fr = ffmpeg.input(frame_filename).filter('scale', 1080, 1920)
        v = ffmpeg.overlay(v, fr)

    # --- 7. Draw Text (Giữ nguyên logic vẽ chữ cũ) ---
    if text_content:
        t_color = text_settings.get("text_color", "#FFFFFF").replace("#", "0x")
        f_size = int(text_settings.get("font_size", 60))
        border_w = int(text_settings.get("stroke_width", 2))
        box_w_pct = float(text_settings.get("box_width_percentage", 0.85))
        y_start_pct = float(text_settings.get("box_y_start", 0.7))

        max_text_width = int(1080 * box_w_pct)
        safe_text = str(text_content).replace("'", "").replace(":", "").replace("%", "").strip().upper()
        wrapped_lines = wrap_text_ffmpeg(safe_text, f_size, max_text_width)

        start_y_px = 1920 * y_start_pct
        line_spacing_px = f_size * 1.2

        for i, line in enumerate(wrapped_lines):
            current_line_y = start_y_px + (i * line_spacing_px)
            v = v.drawtext(
                text=line, fontfile=font_file_clean, fontsize=f_size,
                fontcolor=t_color, borderw=border_w, bordercolor="black",
                shadowcolor="black", shadowx=2, shadowy=2,
                x='(w-text_w)/2', y=str(current_line_y), fix_bounds=True
            )

    try:
        (
            ffmpeg
            .output(v, a_in, output_filename, t=duration, r=30, vcodec='libx264', acodec='aac', pix_fmt='yuv420p', preset='ultrafast')
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
        return True
    except ffmpeg.Error as e:
        print(f"❌ FFmpeg Log:\n{e.stderr.decode('utf8')}")
        return False

# ==============================================================================
# 4. MAIN FLOW (PIPELINE)
# ==============================================================================
def create_video_from_source_video(
        audio_url, source_video_url, resolution_tuple=(1080, 1920),
        output_filename=None,
        title_frame_path=None, content_frame_path=None,
        title_tiktok=None, content_text=None,
        logo_path=None, title_audio_url=None, script_url=None, row_index=None, target_channel_url=None, **kwargs
):
    # Setup
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    if not output_filename: output_filename = f"remix_{timestamp_str}.mp4"

    temp_dir = os.path.join(TEMP_REMIX_DIR, f"task_{timestamp_str}")
    os.makedirs(temp_dir, exist_ok=True)
    original_cwd = os.getcwd()

    print(f"\n📂 TEMP DIR: {temp_dir}")
    print(f"🚀 [Pipeline] Row {row_index}...")
    final_path = os.path.join(TARGET_VIDEO_FOLDER, output_filename)

    try:
        # B1. Download Resources
        p_vid_name = "vid.mp4"
        p_aud_main_name = "aud_main.mp3"
        p_aud_title_name = "aud_title.mp3"

        download_or_copy_file(source_video_url, os.path.join(temp_dir, p_vid_name))
        download_or_copy_file(audio_url, os.path.join(temp_dir, p_aud_main_name))
        has_intro = False
        if title_audio_url:
            download_or_copy_file(title_audio_url, os.path.join(temp_dir, p_aud_title_name))
            has_intro = True

        # B2. Load & Merge Config
        cfg = load_render_config(target_channel_url)
        assets = cfg.get("assets", {})

        # --- LOGIC TÌM ASSET ---
        def find_asset_src(arg, key, default_folder):
            # 1. Ưu tiên tham số truyền trực tiếp
            if arg:
                if os.path.exists(arg): return arg
                filename = os.path.basename(arg)
                potential_path = os.path.join(default_folder, filename)
                if os.path.exists(potential_path): return potential_path

            # 2. Lấy từ Config JSON
            val = assets.get(key)
            if val:
                if os.path.exists(val): return val
                p = os.path.join(default_folder, val)
                if os.path.exists(p): return p
            return None

        print("-" * 30)
        print("🔍 CHECK ASSETS:")
        src_t_frame = find_asset_src(title_frame_path, "title_frame_filename", FRAME_DIR)
        src_c_frame = find_asset_src(content_frame_path, "content_frame_filename", FRAME_DIR)
        src_logo = find_asset_src(logo_path, "logo_filename", LOGO_DIR)

        # Font: Ưu tiên font trong config content
        src_font_name = cfg["text_content_settings"].get("font_filename", "arialbd.ttf")
        print(f"   Font: {src_font_name}")
        print("-" * 30)

        # B3. Copy Assets -> Temp
        local_t_frame_name = "frame_intro.png" if src_t_frame else None
        if src_t_frame: shutil.copy2(src_t_frame, os.path.join(temp_dir, local_t_frame_name))

        local_c_frame_name = "frame_content.png" if src_c_frame else None
        if src_c_frame: shutil.copy2(src_c_frame, os.path.join(temp_dir, local_c_frame_name))

        # Copy Font
        font_src_path = None
        possible_fonts = [
            os.path.join(FONT_DIR, src_font_name),
            os.path.join(PROJECT_ROOT, "config", src_font_name),
            os.path.join("C:\\Windows\\Fonts", src_font_name),
            os.path.join("C:\\Windows\\Fonts", "arial.ttf")
        ]
        for p in possible_fonts:
            if os.path.exists(p):
                font_src_path = p
                break
        if font_src_path:
            shutil.copy2(font_src_path, os.path.join(temp_dir, "font.ttf"))
        else:
            print("⚠️ Không tìm thấy font. Sẽ dùng font mặc định hệ thống.")

        # B4. RENDER SEGMENTS
        os.chdir(temp_dir)
        segs = []

        # Segment 1: Intro (Nếu có)
        if has_intro:
            out = "seg1.mp4"
            if render_segment_to_file(p_vid_name, p_aud_title_name, out, cfg["title_settings"], cfg["text_overlay_settings"], title_tiktok, local_t_frame_name, temp_dir):
                segs.append(out)

        # Segment 2: Content
        out2 = "seg2.mp4"
        if render_segment_to_file(p_vid_name, p_aud_main_name, out2, cfg["content_settings"], cfg["text_content_settings"], content_text, local_c_frame_name, temp_dir):
            segs.append(out2)
        else:
            raise Exception("Lỗi Render Content (Main Segment Failed)")

        # B5. CONCAT SEGMENTS
        with open("list.txt", "w", encoding="utf-8") as f:
            for s in segs: f.write(f"file '{s}'\n")

        print("🔗 Concatenating...")
        (
            ffmpeg.input("list.txt", format='concat', safe=0)
            .output("concat.mp4", c='copy').overwrite_output().run(quiet=True)
        )

        # B6. OVERLAY LOGO (Nếu có)
        local_logo_name = "logo.png" if src_logo else None
        if src_logo: shutil.copy2(src_logo, local_logo_name)

        if local_logo_name and os.path.exists(local_logo_name):
            print("🏷️ Logo Overlay...")
            lw = int(assets.get("logo_width", 150))
            (
                ffmpeg.input("concat.mp4")
                .overlay(ffmpeg.input(local_logo_name).filter('scale', lw, -1), x='main_w-overlay_w-30', y='30')
                .output(final_path, vcodec='libx264', acodec='copy', preset='ultrafast')
                .overwrite_output().run(capture_stdout=True, capture_stderr=True)
            )
        else:
            shutil.move("concat.mp4", final_path)

        if os.path.exists(final_path):
            print(f"✅ DONE: {final_path}")
            return final_path

    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback; traceback.print_exc()
    finally:
        os.chdir(original_cwd)
        if os.path.exists(temp_dir): shutil.rmtree(temp_dir, ignore_errors=True)

# ==============================================================================
# TEST
# ==============================================================================
if __name__ == "__main__":
    LINK = "https://www.tiktok.com/@blogtamsu.nghenghiep"
    VID = r"D:\US\Lõm Hóp\Videos\a.mp4"
    AUD1 = "http://45.77.255.186/media/audio/tiktok_Ch%E1%BA%BFt_c%C6%B0%E1%BB%9Di_v%E1%BB%9Bi_thanh__2033f1b2d992.mp3"
    AUD2 = "http://45.77.255.186/media/audio/tiktok_Tr%E1%BB%9Di_%C4%91%E1%BA%A5t_%C6%A1i_ai_d%E1%BA%A1y_fb1aec8fc280.mp3"

    TEST_FRAME_NAME = "nfdkj.png"

    create_video_from_source_video(
        audio_url=AUD2, title_audio_url=AUD1, source_video_url=VID,
        title_tiktok="TEST TEXT WRAP FIXED LIST MODE",
        content_text="TEST TEXT WRAP FIXED LIST MODE",
        row_index=1, target_channel_url=LINK,

        title_frame_path=TEST_FRAME_NAME,
        content_frame_path=TEST_FRAME_NAME
    )