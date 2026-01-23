import streamlit as st
import os  # [QUAN TRỌNG] Nhớ thêm thư viện os
from config.settings import DEFAULT_SHEET_URL, DEFAULT_VOICE_ID, API_KEY

def render_sidebar():
    with st.sidebar:
        st.header("⚙️ Cấu hình Hệ thống")

        # Link tiện ích
        st.link_button("🔗 Clone Video App", "https://ai.studio/apps/drive/19hSBlGZnlzgyM87oebek8LaI64-346kK?fullscreenApplet=true")

        # 1. Nhập API Key
        api_key = st.text_input("🔑 API Key (TTS):", value=API_KEY, type="password")

        # 2. Nhập Link Sheet
        sheet_url = st.text_input("📊 Link Google Sheet:", value=DEFAULT_SHEET_URL)

        # 3. Nhập Voice ID
        voice_id = st.text_input("🗣️ Voice ID:", value=DEFAULT_VOICE_ID)

        st.divider()

        # ============================================================
        # 🍪 PHẦN MỚI: QUẢN LÝ FILE COOKIES.TXT
        # ============================================================
        with st.expander("🍪 Chỉnh sửa Cookies (Bấm để mở)"):
            st.caption("Dán nội dung file Netscape Cookies vào đây để fix lỗi TikTok chặn.")

            # 1. Đọc nội dung hiện tại của file cookies.txt
            current_content = ""
            if os.path.exists("cookies.txt"):
                try:
                    with open("cookies.txt", "r", encoding="utf-8") as f:
                        current_content = f.read()
                except Exception as e:
                    st.error(f"Không đọc được file cookies: {e}")

            # 2. Hiển thị Text Area để sửa
            new_content = st.text_area(
                "Nội dung cookies.txt:",
                value=current_content,
                height=300, # Chiều cao khung nhập
                placeholder="# Netscape HTTP Cookie File\n# http://curl.haxx.se/rfc/cookie_file.html\n..."
            )

            # 3. Nút Lưu
            if st.button("💾 Lưu file Cookies", type="primary", use_container_width=True):
                if new_content.strip():
                    try:
                        with open("cookies.txt", "w", encoding="utf-8") as f:
                            f.write(new_content)
                        st.success("✅ Đã lưu cookies.txt thành công!")
                        # Reload lại app để hệ thống nhận file mới ngay lập tức
                        # st.rerun()
                    except Exception as e:
                        st.error(f"❌ Lỗi khi lưu: {e}")
                else:
                    st.warning("⚠️ Nội dung trống, chưa lưu.")

        st.divider()

        return api_key, sheet_url, voice_id