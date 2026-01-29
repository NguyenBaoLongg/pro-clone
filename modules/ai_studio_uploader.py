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

# Các folder con
# Lưu ý: Selenium UC dùng profile folder khác cấu trúc Playwright một chút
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

def kill_chrome_processes():
    """Giết process Chrome bị treo (Optional)"""
    try:
        if sys.platform == "win32":
            subprocess.run("taskkill /f /im chrome.exe", shell=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            time.sleep(1)
    except: pass

# --- Hàm hỗ trợ Selenium: Tìm phần tử trong Main Frame hoặc tất cả Iframe ---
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
            # Nếu iframe lồng nhau (nested), có thể cần đệ quy thêm ở đây,
            # nhưng thường 1 cấp là đủ cho AI Studio.
        except:
            pass
        finally:
            driver.switch_to.default_content() # Quay lại main để loop tiếp

    return None

def click_element_safe(driver, element):
    """Click bằng JS nếu click thường bị chặn"""
    try:
        element.click()
    except:
        driver.execute_script("arguments[0].click();", element)

def handle_google_login(driver, email, password):
    print("🕵️ Kiểm tra đăng nhập Google...")
    try:
        # Check URL hoặc input email
        is_login_page = False
        if "accounts.google.com" in driver.current_url:
            is_login_page = True
        else:
            try:
                driver.find_element(By.CSS_SELECTOR, 'input[type="email"]')
                is_login_page = True
            except: pass

        if is_login_page:
            if not email or not password:
                print("⚠️ Thiếu Email/Pass. Chờ 60s để nhập tay...")
                time.sleep(60); return

            # Nhập Email
            try:
                email_input = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="email"]'))
                )
                email_input.clear()
                email_input.send_keys(email)
                time.sleep(1)
                email_input.send_keys(Keys.ENTER)
                time.sleep(3)
            except: pass

            # Nhập Pass
            try:
                pass_input = WebDriverWait(driver, 10).until(
                    EC.visibility_of_element_located((By.CSS_SELECTOR, 'input[type="password"]'))
                )
                pass_input.click()
                pass_input.send_keys(password)
                time.sleep(1)
                pass_input.send_keys(Keys.ENTER)
                time.sleep(5)
            except:
                print("⚠️ Không thấy ô nhập pass hoặc đã login xong.")

            print("✅ Đã Login (hoặc thử login).")
            # Chờ chuyển hướng
            try:
                WebDriverWait(driver, 60).until(EC.url_contains("ai.studio"))
            except: pass
        else:
            print("✅ Đã đăng nhập sẵn.")
    except Exception as e:
        print(f"⚠️ Lỗi login (Bỏ qua): {e}")

def run_ai_studio_uploader():
    target_url, settings_video, gg_email, gg_pass = load_settings()

    if not target_url:
        print("❌ Thiếu AI Studio URL.")
        return False

    final_video_path = get_target_video_file(settings_video)
    if not final_video_path:
        print(f"❌ LỖI: Không tìm thấy file video nào để upload trong {TEMP_DIR}!")
        return False

    print(f"🚀 [Module AI - Selenium] Bắt đầu upload file: {os.path.basename(final_video_path)}")

    # Cấu hình Undetected Chromedriver
    options = uc.ChromeOptions()
    options.add_argument(f"--user-data-dir={USER_DATA_DIR}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-infobars")
    # options.add_argument("--headless") # Bỏ comment nếu muốn chạy ẩn (thường không khuyến khích với Google Login)

    driver = None
    try:
        driver = uc.Chrome(options=options, use_subprocess=True)
        driver.maximize_window()

        print("🔗 Truy cập AI Studio...")
        driver.get(target_url)
        time.sleep(5)

        # 1. Xử lý nút Log in / Sign in ban đầu (nếu có)
        try:
            # Tìm nút có chữ Log in hoặc Sign in
            login_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Log in') or contains(text(), 'Sign in')]")
            click_element_safe(driver, login_btn)
            time.sleep(3)
        except: pass

        # 2. Xử lý Login Google
        handle_google_login(driver, gg_email, gg_pass)
        time.sleep(5)

        # 3. Nút Continue to app (nếu có)
        try:
            continue_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Continue to the app')]")
            click_element_safe(driver, continue_btn)
            time.sleep(2)
        except: pass

        # 4. Tìm App 'Video Viral Clone'
        print("🔍 Tìm App 'Video Viral Clone'...")
        clicked_app = False

        # Thử tìm bằng text chính xác
        app_btn = find_element_recursive(driver, By.XPATH, "//button[contains(text(), 'Video Viral Clone')]")
        if app_btn:
            # Cần switch vào frame chứa nút đó để click (nếu find_element_recursive tìm thấy trong frame)
            # Do hàm find_element_recursive trả về element nhưng reset về default_content, ta cần logic switch lại
            # Cách đơn giản hơn với Selenium: Loop lại để thao tác

            # Logic đơn giản hóa: Thử click ở main, nếu lỗi thì tìm trong iframe
            try:
                app_btn.click() # Thử click trực tiếp (nếu ở main)
                clicked_app = True
            except:
                # Nếu không click được, có thể nó nằm trong iframe, ta lặp lại logic tìm & click
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Video Viral Clone')]")
                        click_element_safe(driver, btn)
                        clicked_app = True
                        driver.switch_to.default_content()
                        break
                    except:
                        driver.switch_to.default_content()

        # Fallback: CSS class text-slate-500
        if not clicked_app:
            try:
                css_btn = driver.find_element(By.CSS_SELECTOR, "button.text-slate-500")
                if "Video Viral Clone" in css_btn.text:
                    click_element_safe(driver, css_btn)
                    clicked_app = True
            except: pass

        time.sleep(3)

        # 5. Upload Video
        print("📤 Upload Video...")
        file_input = find_element_recursive(driver, By.CSS_SELECTOR, 'input[type="file"][accept="video/*"]')

        # Nếu tìm thấy file_input, ta phải đảm bảo đang ở đúng context (Frame) để send_keys
        # Logic này hơi phức tạp với hàm đệ quy, nên ta làm thủ công lại cho chắc
        upload_success = False

        # Check Main Frame
        try:
            fi = driver.find_element(By.CSS_SELECTOR, 'input[type="file"][accept="video/*"]')
            fi.send_keys(final_video_path)
            upload_success = True
        except:
            # Check Iframe
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            for iframe in iframes:
                try:
                    driver.switch_to.frame(iframe)
                    fi = driver.find_element(By.CSS_SELECTOR, 'input[type="file"][accept="video/*"]')
                    fi.send_keys(final_video_path)
                    upload_success = True
                    driver.switch_to.default_content()
                    break
                except:
                    driver.switch_to.default_content()

        if upload_success:
            print("✅ Upload thành công!")
            time.sleep(5)
        else:
            print("❌ Lỗi: Không thấy ô Upload.")
            return False

        # 6. Click 'Bắt đầu Clone Viral'
        print("▶️ Click 'Bắt đầu Clone Viral'...")
        clicked_start = False

        # Check Main & Iframes
        xpath_start = "//button[contains(text(), 'Bắt đầu Clone Viral')]"
        try:
            btn = driver.find_element(By.XPATH, xpath_start)
            click_element_safe(driver, btn)
            clicked_start = True
        except:
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            for iframe in iframes:
                try:
                    driver.switch_to.frame(iframe)
                    btn = driver.find_element(By.XPATH, xpath_start)
                    click_element_safe(driver, btn)
                    clicked_start = True
                    driver.switch_to.default_content()
                    break
                except:
                    driver.switch_to.default_content()

        if not clicked_start:
            print("❌ Không thấy nút Start.")
            return False

        # 7. Vòng lặp chờ xử lý
        print("⏳ Chờ AI xử lý (Giữ tương tác)...")
        clicked_save = False

        # Các từ khóa tìm kiếm
        save_xpaths = [
            "//button[contains(text(), 'Lưu vào Sheet')]",
            "//button[contains(text(), 'Save to Sheet')]",
            "//button[contains(@class, 'bg-blue-600') and contains(text(), 'Lưu')]"
        ]
        resume_xpaths = [
            "//button[contains(text(), 'Launch')]",
            "//button[contains(text(), 'Resume')]",
            "//button[contains(text(), 'Continue')]"
        ]

        action = ActionChains(driver)

        for i in range(60): # Max 5 phút
            # --- Check nút SAVE ---
            # Main frame
            for xpath in save_xpaths:
                try:
                    btn = driver.find_element(By.XPATH, xpath)
                    if btn.is_displayed():
                        print(f"✅ Thấy nút Lưu! Click...")
                        click_element_safe(driver, btn)
                        clicked_save = True
                        break
                except: pass

            # Iframes (nếu chưa thấy ở main)
            if not clicked_save:
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        for xpath in save_xpaths:
                            try:
                                btn = driver.find_element(By.XPATH, xpath)
                                if btn.is_displayed():
                                    print(f"✅ Thấy nút Lưu trong Iframe! Click...")
                                    click_element_safe(driver, btn)
                                    clicked_save = True
                                    break
                            except: pass
                        driver.switch_to.default_content()
                        if clicked_save: break
                    except:
                        driver.switch_to.default_content()

            if clicked_save: break

            # --- Giữ tương tác (Anti-idle) ---
            try:
                # Random mouse move
                width = driver.execute_script("return window.innerWidth")
                height = driver.execute_script("return window.innerHeight")
                x_offset = random.randint(10, 100)
                y_offset = random.randint(10, 100)

                action.move_by_offset(x_offset, y_offset).perform()
                # Reset offset ảo (ActionChains cộng dồn vị trí) - thực tế chỉ cần move là được
                action.move_by_offset(-x_offset, -y_offset).perform()

                # Click Resume/Launch nếu bị pause
                # Check Main
                for r_xpath in resume_xpaths:
                    try:
                        r_btn = driver.find_element(By.XPATH, r_xpath)
                        if r_btn.is_displayed():
                            print("🚀 Click Resume..."); click_element_safe(driver, r_btn); time.sleep(1)
                    except: pass

                # Check Iframes for Resume
                iframes = driver.find_elements(By.TAG_NAME, "iframe")
                for iframe in iframes:
                    try:
                        driver.switch_to.frame(iframe)
                        for r_xpath in resume_xpaths:
                            try:
                                r_btn = driver.find_element(By.XPATH, r_xpath)
                                if r_btn.is_displayed():
                                    print("🚀 Click Resume (Iframe)..."); click_element_safe(driver, r_btn); time.sleep(1)
                            except: pass
                        driver.switch_to.default_content()
                    except: driver.switch_to.default_content()

            except Exception as e:
                pass # Bỏ qua lỗi tương tác chuột

            if i % 2 == 0: print(f"... Chờ ({i+1}/60)")
            time.sleep(5)

        if clicked_save:
            print("🎉 XONG! File đã được lưu."); time.sleep(5)
            return True
        else:
            print("❌ Timeout: Không thấy nút Lưu sau 5 phút.")
            return False

    except Exception as e:
        print(f"❌ Lỗi Runtime: {e}")
        return False
    finally:
        if driver:
            try:
                driver.quit()
            except: pass

if __name__ == "__main__":
    run_ai_studio_uploader()