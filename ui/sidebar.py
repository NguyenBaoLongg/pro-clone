import streamlit as st
import os
import json
from config.settings import DEFAULT_SHEET_URL, DEFAULT_VOICE_ID, API_KEY

def render_sidebar():
    with st.sidebar:
        st.header("⚙️ Menu Hệ thống")

        # 1. ĐỊNH NGHĨA NAV_SELECTION (Quan trọng: Phải nằm đây)
        nav_selection = st.radio(
            "Chọn chế độ làm việc:",
            ["🤖 Auto Bot Manager", "🎬 Edit Video Thủ công"],
            index=0,
            captions=["Tải từng video, chỉnh sửa chi tiết", "Cấu hình chạy tự động hàng loạt"]
        )

        st.divider()

        # ============================================================
        # [BƯỚC 1] LOAD DỮ LIỆU TỪ FILE JSON
        # ============================================================
        # Giá trị mặc định
        current_api_key = API_KEY
        current_sheet_url = DEFAULT_SHEET_URL
        current_voice_id = DEFAULT_VOICE_ID
        current_ai_studio_url = ""

        # Đọc file settings
        if os.path.exists("user_settings.json"):
            try:
                with open("user_settings.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                    current_api_key = data.get("api_key", API_KEY)
                    current_sheet_url = data.get("sheet_url", DEFAULT_SHEET_URL)
                    current_voice_id = data.get("voice_id", DEFAULT_VOICE_ID)
                    current_ai_studio_url = data.get("ai_studio_url", "")
            except Exception as e:
                st.error(f"⚠️ Lỗi đọc file settings: {e}")

        # ============================================================
        # [BƯỚC 2] HIỂN THỊ UI & NÚT LƯU
        # ============================================================
        st.subheader("Cấu hình API & Link")

        api_key = st.text_input("🔑 API Key (TTS):", value=current_api_key, type="password")
        sheet_url = st.text_input("📊 Link Google Apps Script:", value=current_sheet_url)
        voice_id = st.text_input("🗣️ Voice ID:", value=current_voice_id)
        ai_studio_url = st.text_input("🧠 Link Google AI Studio:", value=current_ai_studio_url)

        # --- NÚT LƯU CẤU HÌNH ---
        if st.button("💾 LƯU CẤU HÌNH API", type="primary", use_container_width=True):
            new_settings = {
                "api_key": api_key.strip(),
                "sheet_url": sheet_url.strip(),
                "voice_id": voice_id.strip(),
                "ai_studio_url": ai_studio_url.strip()
            }

            try:
                with open("user_settings.json", "w", encoding="utf-8") as f:
                    json.dump(new_settings, f, indent=4, ensure_ascii=False)
                st.success("✅ Đã lưu cấu hình thành công!")
            except Exception as e:
                st.error(f"❌ Không lưu được file: {e}")

        st.divider()

        # ============================================================
        # [BƯỚC 3] QUẢN LÝ COOKIES
        # ============================================================
        with st.expander("🍪 Chỉnh sửa Cookies"):
            st.caption("Dán nội dung Netscape Cookies vào đây để fix lỗi TikTok.")

            current_cookie = ""
            if os.path.exists("cookies.txt"):
                try:
                    with open("cookies.txt", "r", encoding="utf-8") as f:
                        current_cookie = f.read()
                except: pass

            new_cookie = st.text_area("Nội dung cookies.txt:", value=current_cookie, height=150)

            if st.button("💾 Lưu Cookies", use_container_width=True):
                if new_cookie.strip():
                    try:
                        with open("cookies.txt", "w", encoding="utf-8") as f:
                            f.write(new_cookie)
                        st.success("✅ Đã lưu cookies!")
                    except Exception as e:
                        st.error(f"Lỗi lưu cookies: {e}")
                else:
                    st.warning("Nội dung trống.")

        # [QUAN TRỌNG] Trả về đủ 5 biến (bao gồm nav_selection)
        return api_key, sheet_url, voice_id, ai_studio_url, nav_selection