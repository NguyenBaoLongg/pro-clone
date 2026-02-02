import streamlit as st
import json
import os
import time
import subprocess
import sys
from PIL import Image

# ==============================================================================
# 1. CẤU HÌNH ĐƯỜNG DẪN
# ==============================================================================
CURRENT_FILE = os.path.abspath(__file__)
UI_DIR = os.path.dirname(CURRENT_FILE)
PROJECT_ROOT = os.path.dirname(UI_DIR)

CONFIG_DIR = os.path.join(PROJECT_ROOT, "config")
TRACKING_FILE = os.path.join(CONFIG_DIR, "channels_tracking.json")
RENDER_CONFIG_FILE = os.path.join(CONFIG_DIR, "render_config.json")
SCHEDULE_FILE = os.path.join(CONFIG_DIR, "schedule_config.json")

ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
FRAME_DIR = os.path.join(ASSETS_DIR, "frame")
LOGO_DIR = os.path.join(ASSETS_DIR, "logo")
FONT_DIR = os.path.join(ASSETS_DIR, "font")

for d in [FRAME_DIR, LOGO_DIR, FONT_DIR]:
    os.makedirs(d, exist_ok=True)

# --- HELPER FUNCTIONS ---
def load_json(filepath):
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f: return json.load(f)
        except: return []
    return []

def load_schedule_json():
    default_sch = {
        "crawl_times": ["07:00", "12:00", "18:00"],
        "nurture_windows": [{"start": "09:00", "end": "11:00"}, {"start": "15:00", "end": "16:00"}]
    }
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in default_sch.items():
                    if k not in data: data[k] = v
                return data
        except: return default_sch
    return default_sch

def save_json(filepath, data):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def save_uploaded_file(uploaded_file, target_folder):
    if uploaded_file is not None:
        try:
            file_path = os.path.join(target_folder, uploaded_file.name)
            with open(file_path, "wb") as f: f.write(uploaded_file.getbuffer())
            return uploaded_file.name
        except Exception as e:
            st.error(f"Lỗi lưu file: {e}")
    return None

def get_default_render_config(channel_url):
    return {
        "channel_url": channel_url,
        "title_settings": {"source_start": 2.0, "source_end": 5.5, "zoom_factor": 1.3, "manual_x_offset": "center", "manual_y_offset": -150},
        "content_settings": {"source_start": 8.0, "source_end": "auto", "zoom_factor": 1.3, "manual_x_offset": 0, "manual_y_offset": -400},
        "text_overlay_settings": {"font_filename": "Inter_18pt-Bold.ttf", "font_size": 50, "text_color": "#b5045b", "box_width_percentage": 0.65, "box_y_start": 0.7, "box_y_end": 0.8, "alignment": "center"},
        "text_content_settings": {"font_filename": "Inter_18pt-Bold.ttf", "font_size": 35, "text_color": "#FFFFFF", "stroke_width": 3, "box_width_percentage": 0.85, "box_y_start": 0.15, "box_y_end": 0.30, "alignment": "center"},
        "assets": {"title_frame_filename": "", "content_frame_filename": "", "logo_filename": "", "font_filename": "Inter_18pt-Bold.ttf", "logo_width": 150}
    }

# ==============================================================================
# GIAO DIỆN CHÍNH
# ==============================================================================
def render_auto_bot_page():
    st.markdown("## 🤖 Auto Bot Manager")

    # --------------------------------------------------------------------------
    # PHẦN 1: CẤU HÌNH LỊCH TRÌNH TỔNG (GLOBAL)
    # --------------------------------------------------------------------------
    st.info("⏰ **CẤU HÌNH LỊCH TRÌNH (GLOBAL)** - Áp dụng chung cho hệ thống")

    schedule_data = load_schedule_json()

    with st.expander("🛠️ Cài đặt Giờ Quét & Giờ Nuôi Nick", expanded=True):
        sch_col1, sch_col2 = st.columns(2)

        # --- CỘT 1: GIỜ QUÉT (CRAWL) ---
        with sch_col1:
            st.markdown("#### 🕵️ Giờ Quét (Crawl)")
            st.caption("Thời điểm bot sẽ đi tải video mới (HH:MM).")
            current_crawls = schedule_data.get("crawl_times", [])

            c_c1, c_c2 = st.columns([2, 1])
            new_crawl = c_c1.text_input("Thêm giờ (VD: 07:30):", key="new_crawl_input", label_visibility="collapsed", placeholder="07:30")
            if c_c2.button("➕ Thêm", key="btn_add_crawl", use_container_width=True):
                if new_crawl and new_crawl not in current_crawls:
                    current_crawls.append(new_crawl)
                    current_crawls.sort()
                    schedule_data["crawl_times"] = current_crawls
                    save_json(SCHEDULE_FILE, schedule_data)
                    st.toast(f"✅ Đã thêm giờ: {new_crawl}")
                    st.rerun()

            if current_crawls:
                st.write("**Danh sách giờ chạy:**")
                for t in current_crawls:
                    r1, r2 = st.columns([4, 1])
                    r1.code(f"🕒 {t}")
                    if r2.button("❌", key=f"del_crawl_{t}"):
                        current_crawls.remove(t)
                        schedule_data["crawl_times"] = current_crawls
                        save_json(SCHEDULE_FILE, schedule_data)
                        st.rerun()
            else:
                st.warning("⚠️ Chưa set giờ nào.")

        # --- CỘT 2: GIỜ NUÔI (NURTURE) ---
        with sch_col2:
            st.markdown("#### 🍵 Giờ Nuôi (Nurture)")
            st.caption("Khung giờ hệ thống chỉ tương tác (lướt, like), KHÔNG up bài.")
            current_wins = schedule_data.get("nurture_windows", [])

            wc1, wc2, wc3 = st.columns([2, 2, 1])
            n_start = wc1.text_input("Bắt đầu:", placeholder="09:00", key="n_start", label_visibility="collapsed")
            n_end = wc2.text_input("Kết thúc:", placeholder="11:00", key="n_end", label_visibility="collapsed")

            if wc3.button("➕", key="btn_add_win", use_container_width=True):
                if n_start and n_end:
                    new_win = {"start": n_start, "end": n_end}
                    if new_win not in current_wins:
                        current_wins.append(new_win)
                        schedule_data["nurture_windows"] = current_wins
                        save_json(SCHEDULE_FILE, schedule_data)
                        st.toast(f"✅ Đã thêm khung: {n_start}-{n_end}")
                        st.rerun()

            if current_wins:
                st.write("**Khung giờ đang có:**")
                for i, w in enumerate(current_wins):
                    r1, r2 = st.columns([4, 1])
                    r1.info(f"🍵 {w['start']} - {w['end']}")
                    if r2.button("❌", key=f"del_win_{i}"):
                        current_wins.pop(i)
                        schedule_data["nurture_windows"] = current_wins
                        save_json(SCHEDULE_FILE, schedule_data)
                        st.rerun()
            else:
                st.warning("⚠️ Chưa set khung nuôi.")

    st.divider()

    # --------------------------------------------------------------------------
    # PHẦN 2: CẤU HÌNH KÊNH (PER CHANNEL)
    # --------------------------------------------------------------------------
    st.subheader("📺 Cấu hình Kênh TikTok (Từng Kênh)")

    tracking_data = load_json(TRACKING_FILE)
    render_data = load_json(RENDER_CONFIG_FILE)

    col_sel1, col_sel2 = st.columns([3, 1])
    with col_sel1:
        existing_channels = [x.get('channel_url') for x in render_data]
        track_channels = [x.get('channel_url') for x in tracking_data]
        all_channels = list(set([u for u in existing_channels + track_channels if u]))
        all_channels.sort()
        all_channels.insert(0, "➕ Thêm kênh mới...")
        selected_channel = st.selectbox("🎯 Chọn kênh để chỉnh sửa:", all_channels, key="sel_channel_main")
    with col_sel2:
        st.write(""); st.write("")
        if st.button("🔄 Reload DL", use_container_width=True): st.rerun()

    is_new_mode = (selected_channel == "➕ Thêm kênh mới...")
    if is_new_mode:
        new_url = st.text_input("🔗 Link Kênh TikTok mới:", key="inp_new_url")
        active_url = new_url.strip()
        current_tracking = {"channel_url": active_url, "last_video_url": "", "scan_limit": 5, "video_index": 0}
        current_render = get_default_render_config(active_url)
    else:
        st.text_input("🔗 Đang sửa kênh:", value=selected_channel, disabled=True, key="disp_curr_url")
        active_url = selected_channel
        current_render = next((item for item in render_data if item["channel_url"] == selected_channel), None)
        if not current_render: current_render = get_default_render_config(selected_channel)
        current_tracking = next((item for item in tracking_data if item["channel_url"] == selected_channel),
                                {"channel_url": selected_channel, "scan_limit": 5, "video_index": 0})

    if is_new_mode and not active_url:
        st.info("👈 Nhập link và bấm Enter để bắt đầu cấu hình.")
        return

    # FORM CẤU HÌNH KÊNH
    with st.form("channel_config_form"):
        tabs = st.tabs(["📡 1. Tracking", "✂️ 2. Time & Zoom", "📝 3. Text Overlay", "🖼️ 4. Assets"])

        # TAB 1: TRACKING
        with tabs[0]:
            c1, c2 = st.columns(2)
            with c1:
                form_scan_limit = st.number_input("Scan Limit:", value=int(current_tracking.get("scan_limit", 5)), key="trk_limit")
                form_video_index = st.number_input("Video Index:", value=int(current_tracking.get("video_index", 0)), key="trk_idx")
            with c2: st.info(f"Last URL đã làm: {current_tracking.get('last_video_url', 'Chưa có')}")

        # TAB 2: TIME & ZOOM - [ĐÃ SỬA LỖI TRÙNG KEY Ở ĐÂY]
        with tabs[1]:
            ts = current_render.get("title_settings", {})
            cs = current_render.get("content_settings", {})
            c_t, c_c = st.columns(2)

            # --- Cột Intro (Thêm key='t_...') ---
            with c_t:
                st.markdown("**🎬 Intro**")
                t_st = st.number_input("Start (s):", value=float(ts.get("source_start", 2.0)), key="t_start")
                t_en = st.number_input("End (s):", value=float(ts.get("source_end", 5.5)), key="t_end")
                t_zm = st.number_input("Zoom:", value=float(ts.get("zoom_factor", 1.3)), key="t_zoom")
                t_ox = st.text_input("Off X:", value=str(ts.get("manual_x_offset", "center")), key="t_offx")
                t_oy = st.text_input("Off Y:", value=str(ts.get("manual_y_offset", -150)), key="t_offy")

            # --- Cột Content (Thêm key='c_...') ---
            with c_c:
                st.markdown("**📺 Content**")
                c_st = st.number_input("Start (s):", value=float(cs.get("source_start", 8.0)), key="c_start")
                c_en = st.text_input("End (auto/s):", value=str(cs.get("source_end", "auto")), key="c_end")
                c_zm = st.number_input("Zoom:", value=float(cs.get("zoom_factor", 1.3)), key="c_zoom")
                c_ox = st.text_input("Off X:", value=str(cs.get("manual_x_offset", 0)), key="c_offx")
                c_oy = st.text_input("Off Y:", value=str(cs.get("manual_y_offset", -400)), key="c_offy")

        # TAB 3: TEXT - [THÊM KEY ĐỂ AN TOÀN]
        with tabs[2]:
            tx1 = current_render.get("text_overlay_settings", {})
            tx2 = current_render.get("text_content_settings", {})

            with st.expander("🅰️ Text 1 (Intro)", expanded=True):
                c3a, c3b = st.columns(2)
                with c3a:
                    tx1_fn = st.text_input("Font 1:", value=tx1.get("font_filename", "Inter_18pt-Bold.ttf"), key="tx1_font")
                    tx1_sz = st.number_input("Size 1:", value=int(tx1.get("font_size", 50)), key="tx1_size")
                    tx1_cl = st.color_picker("Color 1:", value=tx1.get("text_color", "#b5045b"), key="tx1_color")
                with c3b:
                    tx1_bw = st.slider("Width % 1:", 0.0, 1.0, float(tx1.get("box_width_percentage", 0.65)), key="tx1_width")
                    tx1_y = st.slider("Pos Y 1:", 0.0, 1.0, (float(tx1.get("box_y_start", 0.7)), float(tx1.get("box_y_end", 0.8))), key="tx1_posy")

            with st.expander("🅱️ Text 2 (Content)", expanded=False):
                c3c, c3d = st.columns(2)
                with c3c:
                    tx2_fn = st.text_input("Font 2:", value=tx2.get("font_filename", "Inter_18pt-Bold.ttf"), key="tx2_font")
                    tx2_sz = st.number_input("Size 2:", value=int(tx2.get("font_size", 35)), key="tx2_size")
                    tx2_cl = st.color_picker("Color 2:", value=tx2.get("text_color", "#FFFFFF"), key="tx2_color")
                with c3d:
                    tx2_bw = st.slider("Width % 2:", 0.0, 1.0, float(tx2.get("box_width_percentage", 0.85)), key="tx2_width")
                    tx2_y = st.slider("Pos Y 2:", 0.0, 1.0, (float(tx2.get("box_y_start", 0.7)), float(tx2.get("box_y_end", 0.8))), key="tx2_posy")

        # TAB 4: ASSETS
        with tabs[3]:
            ast = current_render.get("assets", {})
            c4a, c4b = st.columns([1,1])
            with c4a:
                up_t = st.file_uploader("Intro Frame", type=["png", "jpg"], key="up_t")
                if up_t: saved = save_uploaded_file(up_t, FRAME_DIR)
                as_t_fr = st.text_input("Intro File:", value=saved if up_t else ast.get("title_frame_filename", ""), key="as_intro_file")
            with c4b:
                up_c = st.file_uploader("Content Frame", type=["png", "jpg"], key="up_c")
                if up_c: saved = save_uploaded_file(up_c, FRAME_DIR)
                as_c_fr = st.text_input("Content File:", value=saved if up_c else ast.get("content_frame_filename", ""), key="as_content_file")

            c4c, c4d = st.columns([1,1])
            with c4c:
                up_lg = st.file_uploader("Logo", type=["png"], key="up_lg")
                if up_lg: saved = save_uploaded_file(up_lg, LOGO_DIR)
                as_lg = st.text_input("Logo File:", value=saved if up_lg else ast.get("logo_filename", ""), key="as_logo_file")
            with c4d:
                up_ft = st.file_uploader("Font", type=["ttf"], key="up_ft")
                if up_ft: saved = save_uploaded_file(up_ft, FONT_DIR)
                as_ft = st.text_input("Font File:", value=saved if up_ft else ast.get("font_filename", "Inter_18pt-Bold.ttf"), key="as_font_file")

        st.write("")
        b1, b2 = st.columns(2)
        with b1:
            save_channel = st.form_submit_button("💾 LƯU CẤU HÌNH KÊNH", type="primary", use_container_width=True)
        with b2:
            run_bot = st.form_submit_button("🚀 KHỞI ĐỘNG SCHEDULER", use_container_width=True)

    # --- XỬ LÝ LƯU KÊNH & CHẠY BOT ---
    if save_channel or run_bot:
        if "http" not in active_url: st.error("Link kênh lỗi!"); return

        def si(v): return int(v) if str(v).lstrip('-').isdigit() else v
        def sf(v): return "auto" if str(v).lower() == "auto" else float(v)

        # Update Config
        upd_track = {"channel_url": active_url, "last_video_url": current_tracking.get("last_video_url", ""), "scan_limit": form_scan_limit, "video_index": form_video_index}

        upd_rend = {
            "channel_url": active_url,
            "title_settings": {"source_start": t_st, "source_end": t_en, "zoom_factor": t_zm, "manual_x_offset": si(t_ox), "manual_y_offset": si(t_oy)},
            "content_settings": {"source_start": c_st, "source_end": sf(c_en), "zoom_factor": c_zm, "manual_x_offset": si(c_ox), "manual_y_offset": si(c_oy)},
            "text_overlay_settings": {"font_filename": tx1_fn, "font_size": tx1_sz, "text_color": tx1_cl, "box_width_percentage": tx1_bw, "box_y_start": tx1_y[0], "box_y_end": tx1_y[1]},
            "text_content_settings": {"font_filename": tx2_fn, "font_size": tx2_sz, "text_color": tx2_cl, "box_width_percentage": tx2_bw, "box_y_start": tx2_y[0], "box_y_end": tx2_y[1]},
            "assets": {"title_frame_filename": as_t_fr, "content_frame_filename": as_c_fr, "font_filename": as_ft, "logo_filename": as_lg}
        }

        # Save Logic
        f_t = False
        for i, it in enumerate(tracking_data):
            if it["channel_url"].strip() == active_url: tracking_data[i] = upd_track; f_t = True; break
        if not f_t: tracking_data.append(upd_track)

        f_r = False
        for i, it in enumerate(render_data):
            if it["channel_url"].strip() == active_url: render_data[i] = upd_rend; f_r = True; break
        if not f_r: render_data.append(upd_rend)

        save_json(TRACKING_FILE, tracking_data)
        save_json(RENDER_CONFIG_FILE, render_data)
        st.toast(f"✅ Đã lưu cấu hình cho kênh: {active_url}")

        if run_bot:
            script_path = os.path.join(PROJECT_ROOT, "scheduler_manager.py")
            if os.path.exists(script_path):
                st.info(f"🚀 Đang chạy {script_path}...")
                log_container = st.empty()
                full_log = ""
                try:
                    cmd = [sys.executable, "-u", script_path]
                    process = subprocess.Popen(cmd, cwd=PROJECT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
                    while True:
                        line = process.stdout.readline()
                        if line:
                            full_log += line
                            display_log = "\n".join(full_log.splitlines()[-20:])
                            log_container.code(display_log, language="bash")
                        if not line and process.poll() is not None: break
                    st.success("Đã dừng Bot.")
                except Exception as e: st.error(f"Lỗi: {e}")
            else: st.error("Thiếu file scheduler_manager.py")
        else:
            time.sleep(0.5); st.rerun()