import sys
import os
import multiprocessing
import json      # 强制导入，解决 No module named 'json'
import requests  # 强制导入，解决 No module named 'requests'

# ★ 关键：必须显式导入所有用到的界面零件
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFont  # 解决 QFont is not defined 报错

# ★ 物理路径加固：确保程序能找到子文件夹
if getattr(sys, 'frozen', False):
    basedir = sys._MEIPASS
else:
    basedir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, basedir)

def start_app():
    # 延迟导入，确保 sys.path 已经生效
    try:
        from ui.main_window import MainWindow
        
        app = QApplication(sys.argv)
        # 显式使用 QFont
        app.setFont(QFont("Microsoft YaHei", 9))
        
        window = MainWindow()
        window.show()
        sys.exit(app.exec())
        
    except Exception as e:
        # 这里的 QMessageBox 需要在 app 之后
        temp_app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "启动失败", f"致命错误: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    multiprocessing.freeze_support() # 解决 Windows 打包死循环
    start_app()