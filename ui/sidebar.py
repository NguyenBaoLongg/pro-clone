import streamlit as st
import os
import json
import time
from config.settings import DEFAULT_SHEET_URL, DEFAULT_VOICE_ID, API_KEY

def render_sidebar():
    with st.sidebar:
        st.header("⚙️ Menu Hệ thống")

        # 1. Định nghĩa điều hướng
        nav_selection = st.radio(
            "Chọn chế độ làm việc:",
            ["🤖 Auto Bot Manager", "🎬 Edit Video Thủ công", "⏱️ Cấu hình Thời gian"],
            index=0,
            captions=[
                "Chạy tự động hàng loạt từ Sheet",
                "Tải từng video, chỉnh sửa chi tiết",
                "Cài đặt lịch trình Quét & Nuôi nick hệ thống"
            ]
        )

        st.divider()

        # ============================================================
        # HIỂN THỊ UI THEO NAV_SELECTION
        # ============================================================

        # Nếu là tab Thời gian: Sidebar sẽ không hiển thị input rườm rà
        if nav_selection == "⏱️ Cấu hình Thời gian":
            st.info("💡 Bạn đang ở chế độ thiết lập **Lịch trình Hệ thống (Global)**.")
            st.caption("Vui lòng cấu hình chi tiết ở màn hình bên phải.")

            # Trả về các giá trị mặc định/hiện tại từ file để không gây lỗi biến chưa định nghĩa
            if os.path.exists("user_settings.json"):
                with open("user_settings.json", "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("api_key"), data.get("sheet_url"), data.get("voice_id"), data.get("ai_studio_url"), nav_selection

        # Nếu là các tab Manager/Edit: Hiển thị API như bình thường
        else:
            st.subheader("🔑 Cấu hình API & Link")

            # Load dữ liệu cũ
            current_api = API_KEY
            current_sheet = DEFAULT_SHEET_URL
            current_voice = DEFAULT_VOICE_ID
            current_ai = ""

            if os.path.exists("user_settings.json"):
                try:
                    with open("user_settings.json", "r", encoding="utf-8") as f:
                        data = json.load(f)
                        current_api = data.get("api_key", API_KEY)
                        current_sheet = data.get("sheet_url", DEFAULT_SHEET_URL)
                        current_voice = data.get("voice_id", DEFAULT_VOICE_ID)
                        current_ai = data.get("ai_studio_url", "")
                except: pass

            api_key = st.text_input("API Key (TTS):", value=current_api, type="password")
            sheet_url = st.text_input("Link Google Apps Script:", value=current_sheet)
            voice_id = st.text_input("Voice ID:", value=current_voice)
            ai_studio_url = st.text_input("Link Google AI Studio:", value=current_ai)

            if st.button("💾 LƯU CẤU HÌNH API", type="primary", use_container_width=True):
                # Chỉ cập nhật phần API, giữ nguyên phần timing trong file json
                new_data = {"api_key": api_key, "sheet_url": sheet_url, "voice_id": voice_id, "ai_studio_url": ai_studio_url}
                if os.path.exists("user_settings.json"):
                    with open("user_settings.json", "r", encoding="utf-8") as f:
                        old_data = json.load(f)
                        old_data.update(new_data)
                        new_data = old_data

                with open("user_settings.json", "w", encoding="utf-8") as f:
                    json.dump(new_data, f, indent=4, ensure_ascii=False)
                st.success("✅ Đã lưu cấu hình API!")
                time.sleep(0.5)
                st.rerun()

            st.divider()
            with st.expander("🍪 Quản lý Cookies"):
                # ... Code xử lý cookies của bạn ...
                pass

            return api_key, sheet_url, voice_id, ai_studio_url, nav_selection

    return None, None, None, None, nav_selection