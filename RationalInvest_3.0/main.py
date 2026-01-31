"""
RationalInvest 主入口 - v3.2 加固版
===================================
"""
import sys
import logging
from pathlib import Path

# 添加项目根目录到 Python 路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# 导入配置以确保环境就绪
try:
    from config import LOG_DIR, ALGORITHM_VERSION
except ImportError as e:
    print(f"CRITICAL: 无法导入 config.py. 请检查文件完整性。错误: {e}")
    sys.exit(1)

def setup_logging():
    log_file = LOG_DIR / "rational_invest.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    return logging.getLogger('RationalInvest')

def check_dependencies():
    missing = []
    try: import PyQt6
    except ImportError: missing.append('PyQt6')
    try: import requests
    except ImportError: missing.append('requests')
    
    if missing:
        print(f"❌ 缺少依赖库: {', '.join(missing)}")
        print("请运行: pip install PyQt6 requests matplotlib pandas")
        return False
    return True

def main():
    if not check_dependencies():
        return 1
        
    logger = setup_logging()
    logger.info(f"RationalInvest 启动 (内核: {ALGORITHM_VERSION})")
    
    try:
        from storage.storage_manager import get_storage
        get_storage() # 初始化 DB
    except Exception as e:
        logger.error(f"存储初始化失败: {e}")

    try:
        from PyQt6.QtWidgets import QApplication
        from ui.main_window import MainWindow
        
        app = QApplication(sys.argv)
        window = MainWindow()
        window.show()
        return app.exec()
        
    except Exception as e:
        logger.critical(f"启动崩溃: {e}", exc_info=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())