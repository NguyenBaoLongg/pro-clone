import requests

def get_data_from_sheet(script_url, row_number=None):
    if not script_url:
        # Trả về 8 giá trị rỗng để khớp với bên nhận
        return None, None, None, None, None, None, [], "Chưa nhập URL Sheet"

    payload = {"action": "read"}
    if row_number: payload["row"] = int(row_number)

    try:
        res = requests.post(script_url, json=payload, timeout=45)
        data = res.json()

        if data.get("status") == "success":
            # === QUAN TRỌNG: PHẢI TRẢ VỀ ĐỦ 8 GIÁ TRỊ ===
            return (
                data.get("url", "").strip(),            # 1. URL gốc
                data.get("title_text", ""),             # 2. Text Tiêu đề (Cột B)
                data.get("content_text", ""),           # 3. Text Nội dung (Cột C)
                data.get("row"),                        # 4. Số dòng
                data.get("existing_content_audio", ""), # 5. Voice Nội dung cũ (Cột F)
                data.get("existing_title_audio", ""),   # 6. Voice Tiêu đề cũ (Cột D)
                data.get("image_prompts", []),          # 7. List Gợi ý ảnh
                "OK"                                    # 8. Thông báo lỗi (OK)
            )

        return None, None, None, None, None, None, [], f"Lỗi Script: {data.get('message')}"

    except Exception as e:
        return None, None, None, None, None, None, [], str(e)

# === HÀM LƯU CONTENT VOICE (CỘT F) ===
def save_audio_link_to_sheet(script_url, row, audio_link):
    try:
        payload = {"action": "update_audio", "audio_link": audio_link}
        if row: payload["row"] = row

        res = requests.post(script_url, json=payload, timeout=45)
        data = res.json()

        if data.get("status") == "success":
            return data.get("row")
        return False
    except: return False

# === HÀM LƯU TITLE VOICE (CỘT D) ===
def save_title_audio_to_sheet(script_url, row, audio_link):
    try:
        payload = {"action": "update_title_audio", "audio_link": audio_link}
        if row: payload["row"] = row

        res = requests.post(script_url, json=payload, timeout=45)
        data = res.json()

        if data.get("status") == "success":
            return data.get("row")
        return False
    except: return False