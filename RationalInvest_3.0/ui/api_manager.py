"""
RationalInvest API 管理器 - v3.8 数据库统一版
==============================================
核心修复:
1. 移除对 utils.crypto 的依赖
2. 统一使用 storage.storage_manager (SQLite) 存取密钥
"""

import logging
import requests
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Tuple, Callable
from PyQt6.QtCore import QThread, pyqtSignal, QObject

# ★ 关键: 引入数据库存储管理器
from storage.storage_manager import get_storage

logger = logging.getLogger(__name__)

class APIErrorCode(Enum):
    SUCCESS = 0
    INVALID_KEY = 401
    FORBIDDEN = 403
    NOT_FOUND = 404
    RATE_LIMITED = 429
    SERVER_ERROR = 500
    NETWORK_ERROR = -1
    TIMEOUT = -2
    UNKNOWN = -99

@dataclass
class APITestResult:
    success: bool
    error_code: APIErrorCode
    message: str
    details: str
    response_time_ms: Optional[float] = None

ERROR_MESSAGES = {
    'FMP': {
        APIErrorCode.SUCCESS: ("✓ 连接成功", "FMP API Key 验证通过。"),
        APIErrorCode.INVALID_KEY: ("✗ Key 无效", "请检查 Key 是否正确复制。"),
        APIErrorCode.RATE_LIMITED: ("✗ 请求受限", "已达到 API 请求上限。"),
        APIErrorCode.NETWORK_ERROR: ("✗ 网络错误", "无法连接到 FMP 服务器。"),
    },
    'CLAUDE': {
        APIErrorCode.SUCCESS: ("✓ 连接成功", "Claude AI 就绪。"),
        APIErrorCode.INVALID_KEY: ("✗ Key 无效", "请检查 sk-ant- 开头的 Key。"),
    },
    'FRED': {
        APIErrorCode.SUCCESS: ("✓ 连接成功", "宏观数据源就绪。"),
        APIErrorCode.INVALID_KEY: ("✗ Key 无效", "请检查 FRED Key。"),
    }
}

def get_error_message(service: str, error_code: APIErrorCode) -> Tuple[str, str]:
    service = service.upper()
    defaults = ERROR_MESSAGES.get(service, ERROR_MESSAGES['FMP'])
    return defaults.get(error_code, (f"错误 {error_code.value}", "发生未知错误"))

class APITester:
    TIMEOUT = 10
    
    @staticmethod
    def test_fmp(api_key: str) -> APITestResult:
        import time
        url = f"https://financialmodelingprep.com/api/v3/quote/AAPL?apikey={api_key}"
        start = time.time()
        try:
            resp = requests.get(url, timeout=APITester.TIMEOUT)
            dur = (time.time() - start) * 1000
            
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list) and data:
                    return APITestResult(True, APIErrorCode.SUCCESS, *get_error_message('FMP', APIErrorCode.SUCCESS), dur)
                return APITestResult(False, APIErrorCode.INVALID_KEY, *get_error_message('FMP', APIErrorCode.INVALID_KEY), dur)
            elif resp.status_code == 401:
                return APITestResult(False, APIErrorCode.INVALID_KEY, *get_error_message('FMP', APIErrorCode.INVALID_KEY), dur)
            elif resp.status_code == 429:
                return APITestResult(False, APIErrorCode.RATE_LIMITED, *get_error_message('FMP', APIErrorCode.RATE_LIMITED), dur)
            else:
                return APITestResult(False, APIErrorCode.UNKNOWN, f"HTTP {resp.status_code}", resp.text, dur)
        except Exception as e:
            return APITestResult(False, APIErrorCode.NETWORK_ERROR, *get_error_message('FMP', APIErrorCode.NETWORK_ERROR), 0)

    @staticmethod
    def test_claude(api_key: str) -> APITestResult:
        import time
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": api_key, "content-type": "application/json", "anthropic-version": "2023-06-01"}
        data = {"model": "claude-3-haiku-20240307", "max_tokens": 10, "messages": [{"role": "user", "content": "Hi"}]}
        start = time.time()
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=APITester.TIMEOUT)
            dur = (time.time() - start) * 1000
            if resp.status_code == 200:
                return APITestResult(True, APIErrorCode.SUCCESS, *get_error_message('CLAUDE', APIErrorCode.SUCCESS), dur)
            elif resp.status_code == 401:
                return APITestResult(False, APIErrorCode.INVALID_KEY, *get_error_message('CLAUDE', APIErrorCode.INVALID_KEY), dur)
            else:
                return APITestResult(False, APIErrorCode.UNKNOWN, f"HTTP {resp.status_code}", resp.text, dur)
        except Exception as e:
            return APITestResult(False, APIErrorCode.NETWORK_ERROR, str(e), "", 0)

    @staticmethod
    def test_fred(api_key: str) -> APITestResult:
        import time
        url = f"https://api.stlouisfed.org/fred/series/observations?series_id=GDP&api_key={api_key}&file_type=json&limit=1"
        start = time.time()
        try:
            resp = requests.get(url, timeout=APITester.TIMEOUT)
            dur = (time.time() - start) * 1000
            if resp.status_code == 200:
                return APITestResult(True, APIErrorCode.SUCCESS, *get_error_message('FRED', APIErrorCode.SUCCESS), dur)
            elif resp.status_code == 400:
                return APITestResult(False, APIErrorCode.INVALID_KEY, *get_error_message('FRED', APIErrorCode.INVALID_KEY), dur)
            else:
                return APITestResult(False, APIErrorCode.UNKNOWN, f"HTTP {resp.status_code}", resp.text, dur)
        except Exception as e:
            return APITestResult(False, APIErrorCode.NETWORK_ERROR, str(e), "", 0)

class APITestWorkerSignals(QObject):
    started = pyqtSignal(str)
    finished = pyqtSignal(str, object)
    error = pyqtSignal(str, str)

class APITestWorker(QThread):
    def __init__(self, service: str, api_key: str, parent=None):
        super().__init__(parent)
        self.service = service.upper()
        self.api_key = api_key
        self.signals = APITestWorkerSignals()
    
    def run(self):
        self.signals.started.emit(self.service)
        try:
            if self.service == 'FMP': res = APITester.test_fmp(self.api_key)
            elif self.service == 'CLAUDE': res = APITester.test_claude(self.api_key)
            elif self.service == 'FRED': res = APITester.test_fred(self.api_key)
            else: res = APITestResult(False, APIErrorCode.UNKNOWN, "未知服务", "")
            self.signals.finished.emit(self.service, res)
        except Exception as e:
            self.signals.error.emit(self.service, str(e))

class APIManager:
    SERVICE_INFO = {
        'FMP': {'name': 'FMP Data', 'description': '核心财务数据源 (必需)', 'required': True, 'url': 'https://financialmodelingprep.com/developer'},
        'CLAUDE': {'name': 'Claude AI', 'description': 'AI 分析决策 (可选)', 'required': False, 'url': 'https://console.anthropic.com/'},
        'FRED': {'name': 'FRED Macro', 'description': '宏观经济数据 (可选)', 'required': False, 'url': 'https://fred.stlouisfed.org/docs/api/api_key.html'},
    }
    
    def __init__(self):
        # ★ 关键: 使用 SQLite Storage
        self.storage = get_storage()
    
    def get_key(self, service: str) -> Optional[str]:
        # 兼容两种键名格式 FMP 或 FMP_API_KEY
        key = self.storage.api_keys.get_key(service)
        if not key:
            key = self.storage.api_keys.get_key(f"{service}_API_KEY")
        return key
    
    def save_key(self, service: str, api_key: str) -> bool:
        # 统一保存为带后缀的格式，防止混乱
        key_name = f"{service}_API_KEY" if not service.endswith("_API_KEY") else service
        return self.storage.api_keys.save_key(key_name, api_key)
    
    def delete_key(self, service: str) -> bool:
        # 这里的 delete 暂时没有在 storage 中实现，用空字符串覆盖
        return self.save_key(service, "")
    
    def key_exists(self, service: str) -> bool:
        return bool(self.get_key(service))
    
    def get_all_services(self) -> list:
        return list(self.SERVICE_INFO.keys())
    
    def get_service_info(self, service: str) -> dict:
        return self.SERVICE_INFO.get(service, {})

_api_manager_instance = None
def get_api_manager() -> APIManager:
    global _api_manager_instance
    if _api_manager_instance is None:
        _api_manager_instance = APIManager()
    return _api_manager_instance