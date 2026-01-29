import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import StaleElementReferenceException, NoSuchElementException
import time
import os
import random

# ================= ⚙️ CẤU HÌNH NUÔI NICK =================
USER_DATA_DIR = os.path.join(os.getcwd(), "tiktok_profile_data")

CONFIG = {
    "step_delay_min": 2,
    "step_delay_max": 5
}

# ⚠️ CẤU HÌNH TỶ LỆ QUAN TRỌNG (Đã chỉnh sửa cho giống người thật)
PROBABILITY = {
    "scroll_up": 0.08,    # 8% lướt lên xem lại
    "like": 0.15,         # 15% Like (Giảm mạnh để tránh spam)
    "save": 0.05,         # 5% Lưu
    "random_mouse": 0.50  # 50% di chuột ngẫu nhiên
}

class HumanBehavior:
    @staticmethod
    def sleep_random(min_s=None, max_s=None):
        if min_s is None: min_s = CONFIG["step_delay_min"]
        if max_s is None: max_s = CONFIG["step_delay_max"]
        time.sleep(random.uniform(min_s, max_s))

    # ================= 🔍 KIỂM TRA ĐÃ LIKE CHƯA =================
    @staticmethod
    def is_video_liked(driver):
        """Kiểm tra xem video hiện tại đã được tim chưa (để tránh unlike)"""
        try:
            # Tìm thẻ chứa trạng thái Like (thường có aria-pressed hoặc class active)
            # Cách 1: Check nút Button cha
            like_btns = driver.find_elements(By.XPATH, '//button[contains(@class, "ButtonActionItem")]')
            for btn in like_btns:
                aria_label = btn.get_attribute("aria-label")
                aria_pressed = btn.get_attribute("aria-pressed")
                # Nếu nút có label chứa "Like" hoặc "Thích" và đang pressed=true -> Đã like
                if aria_label and ("ike" in aria_label or "hích" in aria_label):
                    if aria_pressed == "true":
                        return True
            return False
        except:
            return False

    # ================= ❤️ LIKE (SMART & SAFE) =================
    @staticmethod
    def safe_like(driver, max_retries=3):
        for i in range(max_retries):
            try:
                # 1. Kiểm tra xem đã Like chưa? Nếu rồi thì bỏ qua ngay.
                if HumanBehavior.is_video_liked(driver):
                    print("      ⚠️ Đã Like trước đó -> Bỏ qua.")
                    return

                # 2. Tìm element
                like_containers = driver.find_elements(By.CSS_SELECTOR, '[data-e2e="like-icon"]')
                if not like_containers:
                    like_containers = driver.find_elements(By.XPATH, '//span[contains(@class, "SpanIconWrapper")]')

                if not like_containers:
                    return

                target_element = like_containers[0]
                if not target_element.is_displayed(): continue

                # 3. Action
                print(f"      ❤️  QUYẾT ĐỊNH: Thả tim (Lần thử {i+1})")
                actions = ActionChains(driver)
                actions.move_to_element(target_element)
                actions.pause(random.uniform(0.2, 0.5))
                actions.click()
                actions.perform()

                HumanBehavior.sleep_random(1, 2)
                return

            except StaleElementReferenceException:
                time.sleep(1)
            except Exception as e:
                print(f"      ⚠️ Lỗi Like: {e}")
                break

    # ================= 🔖 SAVE =================
    @staticmethod
    def safe_save(driver):
        try:
            save_buttons = driver.find_elements(By.CSS_SELECTOR, '[data-e2e="undefined-icon"]')
            if not save_buttons:
                save_buttons = driver.find_elements(By.XPATH, '//button[contains(@class, "ButtonActionItem")]')

            if save_buttons and save_buttons[0].is_enabled():
                print("      🔖 Lưu video")
                save_buttons[0].click()
                HumanBehavior.sleep_random(1, 2)
        except: pass

    # ================= 🤖 TƯƠNG TÁC THÔNG MINH =================
    @staticmethod
    def interact_with_video(driver):
        # Tung xúc xắc tỷ lệ thấp
        rand_val = random.random()

        # Chỉ like nếu random nhỏ hơn 0.15 (15%)
        if rand_val < PROBABILITY["like"]:
            HumanBehavior.safe_like(driver)
        # Nếu không like, thì có cơ hội nhỏ để Save (nằm trong khoảng 15% -> 20%)
        elif rand_val < (PROBABILITY["like"] + PROBABILITY["save"]):
            HumanBehavior.safe_save(driver)
        else:
            print("      😶 Chỉ xem, không tương tác.")

    # ================= 📱 LƯỚT FEED =================
    @staticmethod
    def browse_feed(driver, duration_seconds):
        print(f"☕ Bắt đầu nuôi nick trong {int(duration_seconds / 60)} phút...")

        if "tiktok.com" not in driver.current_url:
            driver.get("https://www.tiktok.com/")
            time.sleep(random.uniform(5, 8))

        start_time = time.time()

        while time.time() - start_time < duration_seconds:
            try:
                body = driver.find_element(By.TAG_NAME, 'body')

                # Scroll
                if random.random() < PROBABILITY["scroll_up"]:
                    print("   ⬆️ Lướt lên")
                    body.send_keys(Keys.ARROW_UP)
                else:
                    body.send_keys(Keys.ARROW_DOWN)
                    print("   ⬇️ Video tiếp theo")

                # Thời gian xem ngẫu nhiên (5s - 25s)
                watch_duration = random.uniform(5, 25)
                print(f"      👀 Đang xem: {watch_duration:.1f}s")

                # [LOGIC MỚI] Quyết định có tương tác hay không dựa trên thời gian xem
                # Người thật thường xem lâu mới like. Nếu video chán (xem < 8s) thì ít khi like.
                should_interact = False

                # Chỉ cân nhắc tương tác nếu xem > 8 giây
                if watch_duration > 8:
                    # Tỷ lệ cân nhắc tương tác là 40%
                    should_interact = random.random() < 0.4

                interact_at = random.uniform(5, watch_duration - 2) if watch_duration > 8 else 0

                slept = 0
                has_interacted = False

                while slept < watch_duration:
                    # Di chuột ngẫu nhiên
                    if random.random() < PROBABILITY["random_mouse"]:
                        try:
                            ac = ActionChains(driver)
                            ac.move_by_offset(random.randint(-15, 15), random.randint(-15, 15))
                            ac.perform()
                            ac.reset_actions()
                        except: pass

                    time.sleep(1)
                    slept += 1

                    # Chỉ tương tác nếu đủ điều kiện
                    if should_interact and not has_interacted and slept >= interact_at:
                        HumanBehavior.interact_with_video(driver)
                        has_interacted = True

            except StaleElementReferenceException:
                time.sleep(1)
                continue
            except Exception as e:
                print(f"⚠️ Lỗi feed: {e}")
                time.sleep(2)

        print("🏁 Kết thúc nuôi nick.")

def start_nurturing(minutes=15):
    if not os.path.exists(USER_DATA_DIR): os.makedirs(USER_DATA_DIR)

    options = uc.ChromeOptions()
    options.add_argument("--no-first-run")
    options.add_argument("--password-store=basic")
    options.add_argument("--mute-audio")

    print(f"🚀 Mở Chrome nuôi nick ({minutes} phút)...")
    driver = None
    try:
        driver = uc.Chrome(options=options, user_data_dir=USER_DATA_DIR, use_subprocess=True)
        driver.get("https://www.tiktok.com/")
        HumanBehavior.browse_feed(driver, minutes * 60)
        return True
    except Exception:
        return False
    finally:
        if driver:
            try: driver.quit()
            except: pass

if __name__ == "__main__":
    start_nurturing(10)