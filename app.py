import streamlit as st
from ui.init_app import setup_page, init_session_state
from ui.sidebar import render_sidebar
from ui.left_panel import render_left_panel
from ui.right_panel import render_right_panel
from ui.auto_bot_ui import render_auto_bot_page
from ui.auto_bot_ui import render_global_schedule_config

# 1. Khởi tạo cấu hình trang & Session
setup_page()
init_session_state()

# 2. Render Sidebar & Lấy lựa chọn điều hướng
# Sidebar lúc này sẽ tự động ẩn các ô nhập API nếu nav_selection == "⏱️ Cấu hình Thời gian"
api_key, sheet_url, voice_id, ai_studio_url, nav_selection = render_sidebar()

# 3. ĐIỀU HƯỚNG GIAO DIỆN CHÍNH
if nav_selection == "⏱️ Cấu hình Thời gian":
    # HIỂN THỊ GIAO DIỆN LỊCH TRÌNH TỔNG (GLOBAL) BÊN PHẢI
    render_global_schedule_config()

elif nav_selection == "🤖 Auto Bot Manager":
    # HIỂN THỊ GIAO DIỆN QUẢN LÝ KÊNH (CHANNEL CONFIG)
    render_auto_bot_page()

else:
    # --- TRƯỜNG HỢP: EDIT VIDEO THỦ CÔNG ---
    col_L, col_R = st.columns([6, 6])
    with col_L:
        render_left_panel(api_key, sheet_url, voice_id)
    with col_R:
        render_right_panel(sheet_url)