import streamlit.web.cli as stcli
import os, sys
import subprocess
import time

def resolve_path(path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, path)
    return os.path.join(os.path.abspath("."), path)

if __name__ == "__main__":
    # 1. Xác định đường dẫn file bot
    bot_filename = "automation_bot.py"
    bot_path = resolve_path(bot_filename)

    # Kiểm tra xem file bot có tồn tại không để tránh lỗi
    if os.path.exists(bot_path):
        print(f"🚀 [SYSTEM] Đang khởi động Bot Tự động ({bot_filename})...")

        # --- KÍCH HOẠT BOT CHẠY NGẦM (BACKGROUND) ---
        # subprocess.Popen giúp chạy bot ở luồng riêng, không làm đơ App chính
        # sys.executable đảm bảo nó dùng đúng Python trong môi trường ảo của bạn
        bot_process = subprocess.Popen([sys.executable, bot_path])

        print("✅ [SYSTEM] Bot đã chạy ngầm! Đang khởi động giao diện...")
    else:
        print(f"⚠️ [WARNING] Không tìm thấy file {bot_filename}, chỉ chạy Web App.")
        bot_process = None

    # 2. Cấu hình chạy Streamlit (Giữ nguyên logic cũ)
    sys.argv = [
        "streamlit",
        "run",
        resolve_path("app.py"),
        "--global.developmentMode=false",
    ]

    # 3. Chạy Streamlit và Quản lý thoát
    try:
        sys.exit(stcli.main())
    except KeyboardInterrupt:
        pass # Bắt lỗi khi người dùng bấm Ctrl+C
    finally:
        # Quan trọng: Khi tắt Web App, phải tắt luôn con Bot ngầm
        if bot_process:
            print("\n🛑 [SYSTEM] Đang tắt Automation Bot...")
            bot_process.terminate()
            bot_process.wait()
            print("👋 Đã tắt toàn bộ hệ thống.")