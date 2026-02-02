import streamlit as st
from ui.init_app import setup_page, init_session_state
from ui.sidebar import render_sidebar
from ui.left_panel import render_left_panel
from ui.right_panel import render_right_panel

# [THÊM MỚI] Import giao diện Auto Bot
from ui.auto_bot_ui import render_auto_bot_page

# 1. Khởi tạo cấu hình trang & Session
setup_page()
init_session_state()

# 2. Render Sidebar & Lấy lựa chọn điều hướng
# Lưu ý: Hàm này bây giờ trả về 4 giá trị (đã thêm nav_selection)
api_key, sheet_url, voice_id, ai_studio_url, nav_selection = render_sidebar()

# 3. Điều hướng giao diện dựa trên Sidebar
if nav_selection == "🤖 Auto Bot Manager":
    # --- TRƯỜNG HỢP 1: HIỂN THỊ GIAO DIỆN AUTO BOT ---
    render_auto_bot_page()

else:
    # --- TRƯỜNG HỢP 2: HIỂN THỊ GIAO DIỆN EDIT THỦ CÔNG ---
    # Chia giao diện chính thành 2 cột như cũ
    col_L, col_R = st.columns([6, 6])

    with col_L:
        # Left Panel: Load Data & Phân tích
        render_left_panel(api_key, sheet_url, voice_id)

    with col_R:
        # Right Panel: Hiển thị công cụ xử lý
        render_right_panel(sheet_url)