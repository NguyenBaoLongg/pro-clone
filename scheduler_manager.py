import json
import os
import time
import random
from datetime import datetime, timedelta
import threading

# Import các module xử lý chính
try:
    from run_viral_bot import (
        get_channel_videos,
        download_tiktok_video,
        process_viral_row,
        get_last_row_index,
        load_channels_tracking,
        update_channel_last_video,
        run_ai_studio_uploader,
        SHEET_URL
    )
    # Import module nuôi nick mới
    from modules.nurture_process.nurture_process import start_nurturing
except ImportError as e:
    print(f"⚠️ [SYSTEM ERROR] Không import được module: {e}")
    print("👉 Hãy đảm bảo các file nurture_process.py và run_viral_bot.py nằm cùng thư mục.")
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
TEMP_VIDEO_DIR = os.path.join(PROJECT_ROOT, "assets", "temp_downloads")

# ================= CẤU HÌNH =================
CONFIG_FILE = "config/schedule_config.json"

class SchedulerManager:
    def __init__(self):
        self.config = self.load_config()
        self.last_crawl_check = ""
        self.stop_event = threading.Event()
        self.is_nurturing_active = False

    def load_config(self):
        """Load cấu hình thời gian"""
        if not os.path.exists(CONFIG_FILE):
            default_config = {
                "crawl_times": ["07:00", "12:00", "18:00"],
                "nurture_windows": [
                    {"start": "09:00", "end": "11:00"},
                    {"start": "15:00", "end": "16:00"}
                ]
            }
            os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(default_config, f, indent=4)
            return default_config

        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_config(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=4)
        print("💾 Đã lưu cấu hình lịch trình.")

    # --- CÁC HÀM QUẢN LÝ THỜI GIAN (User có thể gọi từ UI) ---
    def add_crawl_time(self, time_str):
        if time_str not in self.config["crawl_times"]:
            self.config["crawl_times"].append(time_str)
            self.config["crawl_times"].sort()
            self.save_config()

    def remove_crawl_time(self, time_str):
        if time_str in self.config["crawl_times"]:
            self.config["crawl_times"].remove(time_str)
            self.save_config()

    def add_nurture_window(self, start_time, end_time):
        self.config["nurture_windows"].append({"start": start_time, "end": end_time})
        self.save_config()

    # --- LOGIC QUÉT VIDEO THÔNG MINH (INCREMENTAL) ---
    def smart_crawl_and_process(self):
        """
        Duyệt từng kênh, lấy video từ Mới nhất -> Video lần trước đã lấy.
        """
        if self.is_nurturing_active:
            print("⚠️ Đang trong quá trình nuôi nick, bỏ qua lệnh Crawl này.")
            return

        print("\n🚀 [SCHEDULE] Bắt đầu chu trình quét dữ liệu...")
        channels = load_channels_tracking()

        for ch in channels:
            if self.stop_event.is_set(): break

            url = ch.get("channel_url")
            last_saved = ch.get("last_video_url", "")
            print(f"🔍 Đang quét kênh: {url}")

            # Lấy 15 video mới nhất
            current_videos = get_channel_videos(url, limit=10)

            if not current_videos:
                print("⚠️ Không lấy được video nào.")
                continue

            # Lọc video mới
            new_videos_to_process = []
            for vid_link in current_videos:
                if vid_link == last_saved:
                    print(f"   🛑 Gặp video cũ đã làm. Dừng quét kênh này.")
                    break
                new_videos_to_process.append(vid_link)

            if not new_videos_to_process:
                print("✅ Kênh này chưa có video mới.")
                continue

            print(f"🔥 Phát hiện {len(new_videos_to_process)} video mới! Bắt đầu xử lý...")
            # Đảo ngược để xử lý video cũ nhất trong danh sách mới trước (FIFO)
            new_videos_to_process.reverse()
            print(new_videos_to_process)
            for vid_link in new_videos_to_process:
                if self.stop_event.is_set(): break
                print(f"   ▶️ Đang xử lý: {vid_link}")

                local_path = download_tiktok_video(vid_link, TEMP_VIDEO_DIR)
                if not local_path: continue

                # Gọi AI Studio Extract Text
                ai_ok = run_ai_studio_uploader()

                if ai_ok:
                    print("   ⏳ Đợi Sheet đồng bộ...")
                    time.sleep(10)

                    row_idx = get_last_row_index(SHEET_URL)
                    success = process_viral_row(row_idx, local_path, url)

                    if success:
                        print(f"   ✅ Hoàn tất video: {vid_link}")
                        update_channel_last_video(url, vid_link)
                    else:
                        print("   ❌ Xử lý thất bại.")

                try: os.remove(local_path)
                except: pass

                time.sleep(random.randint(20, 40)) # Nghỉ giữa các video

        print("🏁 [SCHEDULE] Kết thúc chu trình quét.")

    # --- LOGIC NUÔI NICK ---
    def nurture_routine(self, duration_minutes):
        """
        Gọi module nuôi nick chuyên biệt.
        """
        self.is_nurturing_active = True
        print(f"🍵 [NURTURE] Bắt đầu nuôi nick trong {duration_minutes} phút...")

        try:
            # Gọi hàm từ file nurture_process.py
            # Hàm này sẽ mở trình duyệt và tự chạy
            start_nurturing(minutes=duration_minutes)
        except Exception as e:
            print(f"❌ Lỗi quá trình nuôi nick: {e}")
        finally:
            self.is_nurturing_active = False
            print("🏁 [NURTURE] Kết thúc phiên nuôi nick.")

    # --- LOOP CHÍNH ---
    def run_scheduler(self):
        print(f"⏰ Scheduler đã khởi động. Config: {self.config}")

        while not self.stop_event.is_set():
            now = datetime.now()
            current_time_str = now.strftime("%H:%M")

            # 1. ƯU TIÊN KIỂM TRA LỊCH NUÔI (NURTURE)
            # Nếu đang trong giờ nuôi -> Chạy nuôi nick
            active_nurture_window = None

            for window in self.config["nurture_windows"]:
                start_dt = datetime.strptime(window["start"], "%H:%M").replace(year=now.year, month=now.month, day=now.day)
                end_dt = datetime.strptime(window["end"], "%H:%M").replace(year=now.year, month=now.month, day=now.day)

                # Nếu thời gian hiện tại nằm trong khoảng nuôi
                if start_dt <= now <= end_dt:
                    active_nurture_window = end_dt
                    break

            if active_nurture_window and not self.is_nurturing_active:
                # Tính thời gian còn lại trong window này (phút)
                remaining_seconds = (active_nurture_window - now).total_seconds()
                remaining_minutes = int(remaining_seconds / 60)

                if remaining_minutes > 5: # Chỉ chạy nếu còn hơn 5 phút
                    # Chạy nuôi nick (Blocking call - Sẽ dừng ở đây cho đến khi nuôi xong)
                    self.nurture_routine(remaining_minutes)

                    # Sau khi nuôi xong, đợi 1 chút
                    time.sleep(10)
                    continue

            # 2. KIỂM TRA LỊCH QUÉT (CRAWL)
            # Chỉ chạy nếu KHÔNG đang nuôi nick
            if not self.is_nurturing_active:
                if current_time_str in self.config["crawl_times"] and current_time_str != self.last_crawl_check:
                    self.last_crawl_check = current_time_str
                    self.smart_crawl_and_process()

            # Ngủ 20s check lại
            time.sleep(20)

    def stop(self):
        self.stop_event.set()

if __name__ == "__main__":
    bot = SchedulerManager()
    bot.run_scheduler()