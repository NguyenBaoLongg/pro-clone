import json
import time
import os
import sys
import random
import glob
import subprocess

# Thư viện Selenium & Undetected Chromedriver
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# ================= CẤU HÌNH ĐƯỜNG DẪN =================
CURRENT_SCRIPT_PATH = os.path.abspath(__file__)
MODULES_DIR = os.path.dirname(CURRENT_SCRIPT_PATH)
PROJECT_ROOT = os.path.dirname(MODULES_DIR)

SETTINGS_PATH = os.path.join(PROJECT_ROOT, "user_settings.json")

# Định nghĩa folder Assets
ASSETS_DIR = os.path.join(PROJECT_ROOT, "assets")
if not os.path.exists(ASSETS_DIR): os.makedirs(ASSETS_DIR)

USER_DATA_DIR = os.path.join(ASSETS_DIR, "selenium_user_data")
TEMP_DIR = os.path.join(ASSETS_DIR, "temp_downloads")

if not os.path.exists(TEMP_DIR): os.makedirs(TEMP_DIR)
if not os.path.exists(USER_DATA_DIR): os.makedirs(USER_DATA_DIR)
# ======================================================

def load_settings():
    if not os.path.exists(SETTINGS_PATH):
        print(f"❌ [Module AI] Không tìm thấy file settings tại: {SETTINGS_PATH}")
        return None, None, None, None
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return (data.get("ai_studio_url"), data.get("video_path"), data.get("google_email"), data.get("google_password"))
    except Exception as e:
        print(f"❌ [Module AI] Lỗi đọc JSON: {e}")
        return None, None, None, None

def get_target_video_file(settings_video_path):
    if settings_video_path and os.path.exists(settings_video_path):
        return settings_video_path

    print(f"🔍 Đang tìm video trong: {TEMP_DIR}")
    list_files = glob.glob(os.path.join(TEMP_DIR, "*.mp4"))
    if list_files:
        latest_file = max(list_files, key=os.path.getctime)
        return latest_file
    return None

def click_element_safe(driver, element):
    """Click bằng JS nếu click thường bị chặn"""
    try:
        element.click()
    except:
        driver.execute_script("arguments[0].click();", element)

def find_element_recursive(driver, by, value):
    # 1. Tìm ở main content
    try:
        element = driver.find_element(by, value)
        if element.is_displayed():
            return element
    except: pass

    # 2. Tìm trong các iframes
    iframes = driver.find_elements(By.TAG_NAME, "iframe")
    for i, iframe in enumerate(iframes):
        try:
            driver.switch_to.frame(iframe)
            element = driver.find_element(by, value)
            if element.is_displayed():
                return element
        except:
            pass
        finally:
            driver.switch_to.default_content()

    return None

def force_google_logout(driver):
    """Đăng xuất Google và xóa sạch Cookies để ép đăng nhập lại"""
    print("🚪 Đang thực hiện ĐĂNG XUẤT (Logout)...")
    try:
        # 1. Truy cập link đăng xuất của Google
        driver.get("https://accounts.google.com/Logout?hl=en")
        time.sleep(5)

        # 2. Xóa sạch Cookies của trình duyệt
        driver.delete_all_cookies()
        print("🧹 Đã xóa Cookies.")
        time.sleep(2)

        # 3. Điều hướng lại về trang đăng nhập để sẵn sàng cho vòng lặp sau
        driver.get("https://accounts.google.com/ServiceLogin")
        time.sleep(3)
        print("✅ Đã đăng xuất thành công.")
    except Exception as e:
        print(f"⚠️ Lỗi khi đăng xuất: {e}")

# ======================================================
# HÀM XỬ LÝ ĐĂNG NHẬP (ĐÃ CẬP NHẬT)
# ======================================================
def handle_google_login(driver, email, password):
    print("🕵️ Kiểm tra đăng nhập Google...")
    try:
        # Kiểm tra xem có đang ở trang login không
        current_url = driver.current_url
        is_login_page = "accounts.google.com" in current_url or "signin" in current_url or "login" in current_url

        # Nếu không phải trang login, thử tìm ô nhập email để chắc chắn
        if not is_login_page:
            try:
                driver.find_element(By.CSS_SELECTOR, 'input[type="email"]')
                is_login_page = True
            except: pass

        if is_login_page:
            print("🔑 Phát hiện trang đăng nhập, bắt đầu điền thông tin...")
            if not email or not password:
                print("⚠️ Thiếu Email/Pass trong file cấu hình!")
                return False # Trả về False để báo login thất bại

            # 1. Nhập Email
            try:
                email_input = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
                )
                email_input.clear()
                for char in email: # Nhập từng ký tự để giả người dùng
                    email_input.send_keys(char)
                    time.sleep(0.1)
                time.sleep(1)
                email_input.send_keys(Keys.ENTER)
                time.sleep(3)
            except:
                print("⚠️ Không nhập được Email (có thể đã nhập rồi).")

            # 2. Nhập Password
            try:
                pass_input = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
                )
                pass_input.click()
                for char in password:
                    pass_input.send_keys(char)
                    time.sleep(0.1)
                time.sleep(1)
                pass_input.send_keys(Keys.ENTER)
                time.sleep(5)
            except:
                print("⚠️ Không thấy ô nhập pass (có thể đã login xong).")

            # Kiểm tra url sau khi login
            if "myaccount.google.com" in driver.current_url or "ai.studio" in driver.current_url:
                print("✅ Đăng nhập thành công.")
                return True
        else:
            print("✅ Đã có phiên đăng nhập sẵn.")
            return True

    except Exception as e:
        print(f"⚠️ Lỗi trong quá trình login: {e}")
        return False

def run_ai_studio_uploader():
    # 1. Load Cấu hình
    target_url, settings_video, gg_email, gg_pass = load_settings()
    if not target_url:
        print("❌ Thiếu URL AI Studio.")
        return False

    final_video_path = get_target_video_file(settings_video)
    if not final_video_path:
        print(f"❌ Không tìm thấy video để upload trong {TEMP_DIR}")
        return False

    print(f"🎬 Video sẽ upload: {os.path.basename(final_video_path)}")

    # Cấu hình Chrome
    options = uc.ChromeOptions()
    options.add_argument(f"--user-data-dir={USER_DATA_DIR}") # Lưu session
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-infobars")
    # Tắt dịch và popup restore
    options.add_argument("--disable-features=Translate")
    options.add_argument("--disable-session-crashed-bubble")

    # --- VÒNG LẶP RETRY (Tối đa 2 lần) ---
    MAX_RETRIES = 2

    for attempt in range(MAX_RETRIES):
        print(f"\n{'='*40}")
        print(f"🚀 BẮT ĐẦU QUY TRÌNH (Lần chạy {attempt + 1}/{MAX_RETRIES})")
        print(f"{'='*40}")

        driver = None
        try:
            # Khởi tạo Browser
            driver = uc.Chrome(options=options, version_main=144, user_data_dir=USER_DATA_DIR, use_subprocess=True)
            driver.maximize_window()

            # [LOGIC MỚI] Nếu là lần thử lại, Đăng xuất trước
            if attempt > 0:
                force_google_logout(driver)

            # 1. Vào trang Web
            print("🔗 Truy cập AI Studio...")
            driver.get(target_url)
            time.sleep(5)

            # 2. Xử lý nút 'Log in' ở trang chủ (nếu có)
            try:
                login_btns = driver.find_elements(By.XPATH, "//button[contains(text(), 'Log in') or contains(text(), 'Sign in')]")
                for btn in login_btns:
                    if btn.is_displayed():
                        click_element_safe(driver, btn)
                        time.sleep(3)
                        break
            except: pass

            # 3. Đăng nhập Google
            handle_google_login(driver, gg_email, gg_pass)

            # Check xem đã vào được chưa
            if "accounts.google.com" in driver.current_url and "myaccount" not in driver.current_url:
                print("❌ Vẫn đang kẹt ở trang Login. Thử lại...")
                raise Exception("Login Failed")

            # Nút 'Continue to app'
            try:
                con_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Continue to the app')]")
                click_element_safe(driver, con_btn)
                time.sleep(3)
            except: pass

            # 4. Tìm nút 'Video Viral Clone' (Quan trọng)
            print("🔄 Tìm chọn chế độ 'Video Viral Clone'...")
            switched_mode = False

            # Các XPath có thể xảy ra
            mode_xpaths = [
                "//*[contains(text(), 'Video Viral Clone')]",
                "//div[contains(@class, 'template') and contains(., 'Viral')]"
            ]

            # 4.1 Tìm ở Main Frame
            for xpath in mode_xpaths:
                try:
                    elements = driver.find_elements(By.XPATH, xpath)
                    for el in elements:
                        if el.is_displayed():
                            # Highlight để dễ nhìn
                            driver.execute_script("arguments[0].style.border='3px solid red'", el)
                            time.sleep(0.5)
                            click_element_safe(driver, el)
                            print("✅ Đã click chọn chế độ (Main Frame).")
                            switched_mode = True
                            break
                except: pass
                if switched_mode: break

            # 4.2 Tìm trong Iframe (Nếu chưa thấy)
            if not switched_mode:
                print("⚠️ Tìm trong Iframe...")
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        for xpath in mode_xpaths:
                            try:
                                el = driver.find_element(By.XPATH, xpath)
                                if el.is_displayed():
                                    click_element_safe(driver, el)
                                    print("✅ Đã click chọn chế độ (Iframe).")
                                    switched_mode = True
                                    driver.switch_to.default_content()
                                    break
                            except: pass
                        if switched_mode: break
                        driver.switch_to.default_content()
                    except: driver.switch_to.default_content()

            if not switched_mode:
                print("❌ KHÔNG TÌM THẤY CHẾ ĐỘ 'Video Viral Clone'!")
                raise Exception("Mode Selection Failed")

            time.sleep(5)

            # 5. Upload Video
            print("📤 Upload Video...")
            file_input = None

            # Tìm ô input file
            try:
                file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
            except:
                # Tìm trong iframe
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        file_input = driver.find_element(By.CSS_SELECTOR, 'input[type="file"]')
                        break
                    except:
                        driver.switch_to.default_content()

            if file_input:
                file_input.send_keys(final_video_path)
                print("✅ Đã gửi file video.")
                time.sleep(5)
            else:
                print("❌ Không tìm thấy ô Upload.")
                raise Exception("Upload Input Not Found")

            # 6. Click 'Bắt đầu'
            print("▶️ Kích hoạt xử lý...")
            start_btn_xpath = "//button[contains(text(), 'Bắt đầu') or contains(text(), 'Start') or contains(text(), 'Clone')]"
            clicked_start = False

            # Tìm Main
            try:
                btns = driver.find_elements(By.XPATH, start_btn_xpath)
                for btn in btns:
                    if btn.is_displayed():
                        click_element_safe(driver, btn)
                        clicked_start = True
                        break
            except: pass

            # Tìm Iframe
            if not clicked_start:
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        btns = driver.find_elements(By.XPATH, start_btn_xpath)
                        for btn in btns:
                            if btn.is_displayed():
                                click_element_safe(driver, btn)
                                clicked_start = True
                                driver.switch_to.default_content()
                                break
                    except: driver.switch_to.default_content()
                    if clicked_start: break

            if not clicked_start:
                print("⚠️ Không thấy nút Start (Có thể đã tự chạy).")

            # 7. Chờ kết quả (Loop Wait)
            print("⏳ Đang chờ kết quả từ AI (Tối đa 5 phút)...")
            save_xpaths = [
                "//button[contains(text(), 'Lưu vào Sheet')]",
                "//button[contains(text(), 'Save to Sheet')]",
                "//div[contains(text(), 'Success')]"
            ]

            success = False
            action = ActionChains(driver)

            for i in range(60): # 60 lần x 5s = 5 phút
                # Check nút Save
                for xpath in save_xpaths:
                    try:
                        # Check Main
                        el = driver.find_element(By.XPATH, xpath)
                        if el.is_displayed():
                            print(f"🎉 Phát hiện nút Lưu! (Main Frame)")
                            click_element_safe(driver, el)
                            success = True
                            break
                    except: pass

                    if not success:
                        # Check Iframe
                        iframes = driver.find_elements(By.TAG_NAME, "iframe")
                        for iframe in iframes:
                            try:
                                driver.switch_to.frame(iframe)
                                el = driver.find_element(By.XPATH, xpath)
                                if el.is_displayed():
                                    print(f"🎉 Phát hiện nút Lưu! (Iframe)")
                                    click_element_safe(driver, el)
                                    success = True
                                    driver.switch_to.default_content()
                                    break
                                driver.switch_to.default_content()
                            except: driver.switch_to.default_content()
                    if success: break

                if success: break

                # Anti-Idle (Lắc chuột nhẹ)
                try:
                    action.move_by_offset(10, 10).perform()
                    action.move_by_offset(-10, -10).perform()
                except: pass

                if i % 2 == 0: print(f"... đang xử lý ({i*5}s)")
                time.sleep(5)

            if success:
                print("✅ QUY TRÌNH HOÀN TẤT THÀNH CÔNG!")
                time.sleep(3)
                driver.quit()
                return True
            else:
                print("❌ Timeout: Không thấy kết quả sau 5 phút.")
                raise Exception("Timeout Waiting Results")

        except Exception as e:
            print(f"❌ LỖI LẦN CHẠY {attempt + 1}: {e}")
            if driver:
                try: driver.quit()
                except: pass

            if attempt < MAX_RETRIES - 1:
                print(f"🔄 Sẽ thử lại lần thứ {attempt + 2} (kèm Logout)...")
                time.sleep(5)
                continue # Quay lại đầu vòng lặp
            else:
                print("🛑 Đã hết số lần thử lại. Dừng Tool.")
                return False

    return False

if __name__ == "__main__":
    run_ai_studio_uploader()