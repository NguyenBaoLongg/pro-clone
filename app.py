import streamlit as st
from ui.init_app import setup_page, init_session_state
from ui.sidebar import render_sidebar
from ui.left_panel import render_left_panel
from ui.right_panel import render_right_panel

# 1. Khởi tạo cấu hình trang & Session
setup_page()
init_session_state()

# 2. Render Sidebar (Giao diện chung, không chọn chế độĐã cập nhật link Voice lên Google Sheet nữa)
# Bây giờ hàm này chỉ trả về 3 giá trị
api_key, sheet_url, voice_id = render_sidebar()

# 3. Chia giao diện chính thành 2 cột
col_L, col_R = st.columns([6, 6])

with col_L:
    # Left Panel sẽ đảm nhận vai trò "Bộ não":
    # Khi bấm Load Data -> Nó phân tích Cột A -> Tự set 'work_mode' vào session
    render_left_panel(api_key, sheet_url, voice_id)

with col_R:
    # Right Panel chỉ việc hiển thị giao diện tương ứng với 'work_mode' trong session
    render_right_panel(sheet_url)