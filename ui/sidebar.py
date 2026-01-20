import streamlit as st
from config.settings import DEFAULT_SHEET_URL, DEFAULT_VOICE_ID, API_KEY

def render_sidebar():
    with st.sidebar:
        st.header("⚙️ Cấu hình Hệ thống")
        st.link_button("Clone Vdieo", "https://ai.studio/apps/drive/19hSBlGZnlzgyM87oebek8LaI64-346kK?fullscreenApplet=true")
        # 1. Nhập API Key
        api_key = st.text_input("🔑 API Key (TTS):", value=API_KEY, type="password")

        # 2. Nhập Link Sheet
        sheet_url = st.text_input("googlesheets Link Google Sheet:", value=DEFAULT_SHEET_URL)

        # 3. Nhập Voice ID
        voice_id = st.text_input("🗣️ Voice ID:", value=DEFAULT_VOICE_ID)

        st.divider()
        return api_key, sheet_url, voice_id
