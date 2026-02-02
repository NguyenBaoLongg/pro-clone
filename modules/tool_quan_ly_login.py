from playwright.sync_api import sync_playwright
import os
import time

# ================= CẤU HÌNH ĐƯỜNG DẪN =================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# Lùi lại 1 cấp nếu file này nằm trong thư mục con, hoặc dùng trực tiếp
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)

# Đường dẫn folder profile
BASE_PROFILES_DIR = os.path.join(PROJECT_ROOT,"assets")

if not os.path.exists(BASE_PROFILES_DIR):
    try:
        os.makedirs(BASE_PROFILES_DIR)
    except:
        BASE_PROFILES_DIR = os.path.join(os.getcwd(), "tiktok_data")
        if not os.path.exists(BASE_PROFILES_DIR): os.makedirs(BASE_PROFILES_DIR)
# ======================================================

def open_browser_profile(tiktok_id):
    profile_path = os.path.join(BASE_PROFILES_DIR, tiktok_id)

    print("\n" + "="*60)
    print(f"🚀 Đang mở Profile: {tiktok_id}")
    print(f"📂 Dữ liệu lưu tại: {profile_path}")
    print("⚠️  LƯU Ý: Tool sẽ giữ trình duyệt để bạn thao tác.")
    print("="*60)

    with sync_playwright() as p:
        try:
            # Khởi động trình duyệt "Sạch" - Không script giả mạo
            browser = p.chromium.launch_persistent_context(
                user_data_dir=profile_path,
                headless=False,
                channel="chrome", # Dùng Chrome thật

                # Quan trọng: Giúp chuột click đúng vị trí khi phóng to
                viewport=None,

                args=[
                    "--start-maximized", # Phóng to
                    "--disable-blink-features=AutomationControlled", # Chỉ cần dòng này là đủ để ẩn bot cơ bản
                    "--disable-notifications",
                    "--no-sandbox"
                ]
            )

            page = browser.pages[0]

            # Vào thẳng trang Login TikTok
            print("🔗 Đang vào trang Login TikTok...")
            page.goto("https://ai.studio/apps/drive/1Hhu6vCAeBAer4OGUMdjykzC6Ia81Cfsa?fullscreenApplet=true", timeout=0)

            print("\n🟢 TRÌNH DUYỆT ĐÃ SẴN SÀNG!")
            print("-" * 60)
            print("👉 Bạn hãy tự thao tác Đăng nhập thủ công (Quét QR hoặc SĐT).")
            print("👉 Nếu thấy Avatar hiện lên góc phải là thành công.")
            print("-" * 60)

            # Giữ trình duyệt sống
            input(f"\n❌ SAU KHI ĐĂNG NHẬP XONG, BẤM [ENTER] TẠI ĐÂY ĐỂ LƯU VÀ THOÁT... \n")

            browser.close()
            print("💾 Đã lưu dữ liệu thành công!")

        except Exception as e:
            print(f"❌ Lỗi khởi động: {e}")
            print("💡 Gợi ý: Hãy tắt tất cả cửa sổ Chrome đang mở rồi thử lại.")

def main_menu():
    while True:
        print("\n" + "="*40)
        print("🛠️  TOOL LOGIN TIKTOK (CLEAN VERSION)")
        print("="*40)

        tiktok_id = input("👉 Nhập ID TikTok (Tên thư mục): ").strip()

        if tiktok_id:
            open_browser_profile(tiktok_id)
        else:
            print("⚠️ Chưa nhập ID!")

        cont = input("\nBạn có muốn đăng nhập nick khác không? (y/n): ")
        if cont.lower() != 'y': break

if __name__ == "__main__":
    main_menu()