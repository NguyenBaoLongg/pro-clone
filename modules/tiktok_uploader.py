from playwright.sync_api import sync_playwright
import time
import os
import asyncio
import sys

# ================= CẤU HÌNH UPLOAD =================
USER_DATA_DIR = os.path.join(os.getcwd(), "tiktok_profile_data")
# ===================================================

def get_current_username(page):
    """
    Hàm lấy Username của tài khoản đang đăng nhập.
    Cách hoạt động: Vào trang chủ, tìm avatar hoặc đường dẫn đến profile.
    """
    try:
        print("👤 Đang tự động phát hiện Username...")
        # Cách 1: Lấy từ URL avatar ở góc (thường chứa đường dẫn profile)
        page.goto("https://www.tiktok.com/", timeout=30000)
        page.wait_for_load_state("networkidle")

        # Thử tìm thẻ A chứa link profile (thường ở góc phải trên)
        # Selector này tìm thẻ a có href bắt đầu bằng /@
        profile_link = page.locator('a[href^="/@"]').first
        if profile_link.count() > 0:
            href = profile_link.get_attribute("href") # Dạng /@username
            username = href.replace("/", "") # Thành @username
            print(f"✅ Đã phát hiện Username: {username}")
            return username

        print("⚠️ Không tự lấy được username. Sẽ thử tìm trong Content Studio sau.")
        return None
    except Exception as e:
        print(f"⚠️ Lỗi lấy username: {e}")
        return None

def get_link_from_profile(page, username):
    """
    Cách lấy link BẤT TỬ: Vào thẳng trang cá nhân lấy video đầu tiên.
    """
    try:
        if not username:
            print("❌ Không có username, không thể lấy link theo cách Profile.")
            return None

        profile_url = f"https://www.tiktok.com/{username}"
        print(f"\n🔄 Đang truy cập Profile: {profile_url}")
        page.goto(profile_url, timeout=60000)

        # Đợi danh sách video load (Selector data-e2e rất ổn định)
        print("⏳ Đang tìm video mới nhất...")
        # data-e2e="user-post-item" là thuộc tính chuẩn của TikTok cho video profile
        page.wait_for_selector('[data-e2e="user-post-item"]', timeout=30000)

        # Lấy thẻ a của video đầu tiên
        latest_video = page.locator('[data-e2e="user-post-item"] a').first
        video_link = latest_video.get_attribute("href")

        print(f"✅ Đã lấy được link: {video_link}")
        return video_link

    except Exception as e:
        print(f"⚠️ Lỗi lấy link từ Profile: {e}")
        return None

def upload_video_to_tiktok(video_path, caption):
    if not os.path.exists(video_path):
        print(f"❌ Lỗi: Không tìm thấy file {video_path}")
        return None

    if not caption:
        caption = "Video Remix #fyp #xuhuong"

    print(f"🚀 Bắt đầu Upload TikTok: {os.path.basename(video_path)}")

    uploaded_link = None
    detected_username = None # Biến lưu username

    # Fix lỗi Windows
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            channel="chrome",
            args=["--start-maximized", "--disable-blink-features=AutomationControlled"]
        )

        try:
            page = browser.pages[0]

            # BƯỚC 1: LẤY USERNAME TRƯỚC (Để dùng cho việc lấy link sau này)
            detected_username = get_current_username(page)

            # BƯỚC 2: VÀO TRANG UPLOAD
            print("🔗 Đang vào TikTok Studio...")
            page.goto("https://www.tiktok.com/tiktokstudio/upload", timeout=60000)

            # Check đăng nhập
            time.sleep(3)
            if "login" in page.url:
                print("❌ Bạn chưa đăng nhập! Hãy đăng nhập và chạy lại tool.")
                return None

            # BƯỚC 3: UPLOAD FILE
            print("📤 Đang tải file lên...")
            file_input = page.locator('input[type="file"]')
            file_input.wait_for(state="attached", timeout=30000)
            file_input.set_input_files(video_path)

            # BƯỚC 4: ĐIỀN CAPTION
            print("✍️ Đang xử lý Caption...")
            time.sleep(5) # Chờ popup upload

            # Mẹo: Click vào caption rồi Ctrl+A -> Del để xóa sạch
            editor_selector = 'div[contenteditable="true"]'
            try:
                page.wait_for_selector(editor_selector, timeout=30000)
                page.locator(editor_selector).click()
                page.keyboard.press("Control+A")
                time.sleep(0.5)
                page.keyboard.press("Backspace")
                time.sleep(0.5)
                page.locator(editor_selector).type(str(caption), delay=50)
            except Exception as e:
                print(f"⚠️ Lỗi điền caption (có thể bỏ qua): {e}")

            # BƯỚC 5: CLICK ĐĂNG
            print("🚀 Đang tìm nút Đăng...")
            # Cuộn xuống
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

            post_btn = page.locator('[data-e2e="post_video_button"]')

            # Chờ nút enable
            for _ in range(60): # Chờ tối đa 2 phút (2s * 60)
                is_disabled = post_btn.get_attribute("disabled") is not None
                is_loading = post_btn.get_attribute("data-loading") == "true"

                if not is_disabled and not is_loading:
                    print("✅ Nút Đăng đã sáng. Bấm ngay!")
                    post_btn.click()
                    break
                time.sleep(2)
            else:
                print("❌ Timeout: Nút đăng không sáng sau 2 phút.")
                return None

            # BƯỚC 6: XÁC NHẬN THÀNH CÔNG VÀ LẤY LINK
            print("👀 Đang chờ thông báo thành công...")

            # Chờ URL đổi sang 'manage' HOẶC hiện popup "Post now" / "Uploaded"
            success = False
            for _ in range(30):
                # Check popup "Post now" (đôi khi hiện xác nhận lần 2)
                if page.locator('button:has-text("Post now")').count() > 0:
                    page.locator('button:has-text("Post now")').click()

                # Các dấu hiệu thành công
                if page.locator("text=uploaded").count() > 0 or \
                        page.locator("text=đã được tải lên").count() > 0 or \
                        "manage" in page.url:
                    print("🎉 Phát hiện upload thành công!")
                    success = True
                    break
                time.sleep(1)

            if success:
                # Đợi 5 giây cho TikTok server xử lý video
                time.sleep(5)

                # Dùng cách Profile (Ổn định nhất)
                if detected_username:
                    uploaded_link = get_link_from_profile(page, detected_username)
                else:
                    # Fallback: Nếu không có username thì thử lấy từ URL hiện tại (nếu redirect)
                    print("⚠️ Không có username, thử tìm link trong trang hiện tại...")
                    # Code cũ của bạn có thể đặt ở đây nếu cần dự phòng
            else:
                print("❌ Không xác nhận được trạng thái thành công.")

        except Exception as e:
            print(f"❌ Lỗi nghiêm trọng: {e}")
        finally:
            browser.close()

    return uploaded_link