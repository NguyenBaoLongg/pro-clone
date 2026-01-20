import streamlit.web.cli as stcli
import os, sys

def resolve_path(path):
    # Hàm này giúp tìm đúng đường dẫn file khi chạy bình thường
    # hoặc khi đã đóng gói thành file .exe (PyInstaller)
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, path)
    return os.path.join(os.path.abspath("."), path)

if __name__ == "__main__":
    sys.argv = [
        "streamlit",
        "run",
        resolve_path("app.py"),
        "--global.developmentMode=false",
    ]
    sys.exit(stcli.main())