import requests
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# === HÀM ĐỌC DỮ LIỆU TỪ SHEET ===
def get_data_from_sheet(script_url, row_number=None):
    if not script_url:
        return None, None, None, None, None, None, [], "", "", "Chưa nhập URL Sheet"

    payload = {"action": "read"}
    if row_number: payload["row"] = int(row_number)

    try:
        res = requests.post(script_url, json=payload, timeout=45)
        data = res.json()

        if data.get("status") == "success":
            # Trả về dữ liệu khớp với JSON trả về từ GAS
            return (
                data.get("url", "").strip(),            # 1. URL gốc
                data.get("title_text", ""),             # 2. Text Tiêu đề
                data.get("content_text", ""),           # 3. Text Nội dung
                data.get("row"),                        # 4. Số dòng
                data.get("existing_content_audio", ""), # 5. Voice Nội dung
                data.get("existing_title_audio", ""),   # 6. Voice Tiêu đề
                data.get("image_prompts", []),          # 7. List ảnh
                data.get("original_video_url", ""),     # 8. Link Video Gốc
                data.get("title_tiktok", ""),           # 9. [MỚI] Title TikTok (Cột J)
                "OK"                                    # 10. Msg
            )

        return None, None, None, None, None, None, [], "", "", f"Lỗi Script: {data.get('message')}"

    except Exception as e:
        return None, None, None, None, None, None, [], "", "", str(e)

# === CÁC HÀM LƯU AUDIO (GIỮ NGUYÊN) ===
def save_audio_link_to_sheet(script_url, row, audio_link):
    try:
        payload = {"action": "update_audio", "audio_link": audio_link, "row": row}
        requests.post(script_url, json=payload, timeout=30)
        return True
    except: return False

def save_title_audio_to_sheet(script_url, row, audio_link):
    try:
        payload = {"action": "update_title_audio", "audio_link": audio_link, "row": row}
        requests.post(script_url, json=payload, timeout=30)
        return True
    except: return False

# === [QUAN TRỌNG] HÀM CẬP NHẬT THÔNG TIN TIKTOK ===
# Hàm này thay thế cho save_video_path và save_tiktok_link cũ
# Nó gọi action: "update_tiktok_info" bên GAS
def update_tiktok_info(script_url, row, file_path=None, link_tiktok=None, title_tiktok=None):
    try:
        payload = {
            "action": "update_tiktok_info",
            "row": row
        }

        if file_path: payload["file_path"] = str(file_path)
        if link_tiktok: payload["link_tiktok"] = str(link_tiktok)
        if title_tiktok: payload["title_tiktok"] = str(title_tiktok)

        # Gửi request
        requests.post(script_url, json=payload, timeout=30)
        return True
    except Exception as e:
        print(f"❌ Lỗi update tiktok info: {e}")
        return False

def update_status_to_sheet(sheet_url, row_idx, content):
    """
    Cập nhật link video hoặc trạng thái vào Cột I (Cột thứ 9) của Sheet.
    """
    try:
        # 1. Kết nối lại (đảm bảo logic kết nối giống các hàm trên)
        # Lưu ý: Đảm bảo bạn đã import gspread và ServiceAccountCredentials ở đầu file này rồi
        scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']

        # Đường dẫn file json key (Sửa lại nếu file của bạn tên khác)
        creds_file = 'config/google_credentials.json'

        creds = ServiceAccountCredentials.from_json_keyfile_name(creds_file, scope)
        client = gspread.authorize(creds)

        # 2. Mở Sheet
        sheet = client.open_by_url(sheet_url)
        worksheet = sheet.get_worksheet(0) # Lấy Tab đầu tiên

        # 3. Ghi vào Cột I (Index = 9)
        # row_idx phải chuyển về int
        worksheet.update_cell(int(row_idx), 9, str(content))

        print(f"✅ Đã cập nhật Sheet dòng {row_idx}: {content}")
        return True

    except Exception as e:
        print(f"❌ Lỗi cập nhật Sheet: {e}")
        return False

def update_status_to_sheet(sheet_url, row_idx, content):
    """
    Cập nhật trạng thái hoặc link video vào Sheet.
    Hàm này đóng vai trò Wrapper gọi update_tiktok_info để tránh lỗi Import.
    """
    print(f"📝 Đang cập nhật status cho dòng {row_idx}...")
    # Tận dụng hàm update_tiktok_info đã có để ghi link vào cột Video (Link TikTok)
    # Nếu muốn ghi vào cột khác, bạn cần sửa Apps Script, nhưng tạm thời ghi vào đây là ổn.
    return update_tiktok_info(sheet_url, row_idx, link_tiktok=content)

def get_last_row_index(sheet_url):
    """Hàm lấy số thứ tự dòng cuối cùng có dữ liệu"""
    try:
        # Gửi request action="read" nhưng không chỉ định row để GAS trả về row cuối
        payload = {"action": "read", "row": ""}
        response = requests.post(sheet_url, json=payload, headers={'Content-Type': 'application/json'}, timeout=10)
        data = response.json()

        if data.get("status") == "success":
            # Hàm read của GAS thường trả về dòng nó vừa đọc
            return int(data.get("row", 0))
        return 0
    except Exception as e:
        print(f"❌ Lỗi lấy dòng cuối: {e}")
        return 0