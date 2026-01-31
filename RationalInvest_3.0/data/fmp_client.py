"""
RationalInvest FMP 客户端 - v3.9 数据管道贯通版
======================================================
核心修复: 
1. 确保宏观数据 (Macro) 正确注入 _ai_payload
2. 确保股价 (Price) 强制注入
3. 包含 PortfolioAggregator 防止 ImportError
"""

import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict
import requests
from logic.valuation_engine import ValuationEngine

from PyQt6.QtCore import QObject, pyqtSignal, QThread

from config import (
    BASE_URL, FALLBACK_BASE_URL, is_index, normalize_symbol, sanitize_api_key,
    full_stock_audit, full_index_audit, safe_float, safe_get, safe_list_get,
    fmt_number, fmt_pct, clean_historical_prices, calculate_risk_metrics,
    audit_volatility, calculate_dynamic_wacc, VERSION,
    AUDIT, safe_divide
)

logger = logging.getLogger(__name__)

# --- 数据结构 ---
@dataclass
class MacroData:
    treasury_10y: float = 0.0
    treasury_10y_display: str = "0.00%"
    treasury_2y: float = 0.0
    treasury_2y_display: str = "0.00%"
    yield_curve: float = 0.0
    yield_curve_display: str = "0.00%"
    vix: float = 0.0
    vix_display: str = "0.00"
    timestamp: str = ""
    
    def to_dict(self) -> Dict:
        return asdict(self)

@dataclass
class FetchSummary:
    symbol: str = ""
    mode: str = "stock"
    endpoints_attempted: int = 0
    endpoints_success: int = 0
    endpoints_failed: int = 0
    total_time_ms: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    ai_payload: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return asdict(self)

# --- 客户端 ---
class FMPClient:
    TIMEOUT = 15
    RETRY_COUNT = 2
    
    def __init__(self, api_key: str, log_callback=None):
        self._api_key = sanitize_api_key(api_key)
        self._log_callback = log_callback
        self._session = requests.Session()
    
    def _log(self, msg):
        if self._log_callback: self._log_callback(msg)
        
    def fetch(self, endpoint, params=None):
        if not params: params = {}
        params['apikey'] = self._api_key
        url = f"{BASE_URL}/{endpoint}"
        
        for _ in range(self.RETRY_COUNT):
            try:
                resp = self._session.get(url, params=params, timeout=self.TIMEOUT)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, dict) and 'error' in data: return None, data['error']
                    return data, ""
                time.sleep(1)
            except Exception as e:
                return None, str(e)
        return None, "Max retries"

    def fetch_quote(self, symbol): return self.fetch("quote", {'symbol': symbol})
    def fetch_profile(self, symbol): return self.fetch("profile", {'symbol': symbol})
    def fetch_financial(self, ep, symbol, limit=10): return self.fetch(ep, {'symbol': symbol, 'limit': limit})
    def fetch_historical(self, symbol, days=365):
        start = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        return self.fetch("historical-price-eod/light", {'symbol': symbol, 'from': start})
    def close(self): self._session.close()

# --- 组合聚合器 ---
class PortfolioAggregator:
    @staticmethod
    def from_watchlist(fred_key: str = None) -> 'PortfolioAggregator':
        return PortfolioAggregator(fred_key)

    def __init__(self, fred_key: str = None):
        self.fred_key = fred_key

    def generate(self) -> Dict:
        from storage.storage_manager import get_storage
        storage = get_storage()
        watchlist = storage.watchlist.get_watchlist()
        
        audits = []
        for item in watchlist:
            cached = storage.get_audit(item['symbol'])
            if cached:
                p = cached.get('payload', {}).get('_ai_payload', {})
                audits.append({
                    'symbol': item['symbol'],
                    'price': p.get('valuation_menu', {}).get('current_price_display', 'N/A'),
                    'rating': p.get('forensic_audit', {}).get('synthetic_rating', 'N/A')
                })
        
        return {
            'timestamp': datetime.now().isoformat(),
            'watchlist_audits': audits,
            'count': len(audits)
        }

# --- Worker ---
class FetchWorkerSignals(QObject):
    started = pyqtSignal(str)
    progress = pyqtSignal(str, int, int)
    macro_done = pyqtSignal(dict)
    log = pyqtSignal(str)
    completed = pyqtSignal(dict, dict)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

class DataFetchWorker(QThread):
    def __init__(self, symbol, fmp_key, fred_key=None):
        super().__init__()
        self._symbol = normalize_symbol(symbol)
        self._fmp_key = sanitize_api_key(fmp_key)
        self._fred_key = fred_key
        self.signals = FetchWorkerSignals()
        self.summary = FetchSummary(symbol=self._symbol)
        
    def run(self):
        try:
            self.signals.started.emit(self._symbol)
            client = FMPClient(self._fmp_key, lambda m: self.signals.log.emit(m))
            
            # 1. 抓取数据
            data = {}
            for ep in ['quote', 'profile', 'enterprise-values']:
                res, _ = getattr(client, f"fetch_{ep.replace('-','_')}")(self._symbol) if hasattr(client, f"fetch_{ep.replace('-','_')}") else client.fetch(ep, {'symbol': self._symbol})
                if res: data[ep] = res
                
            for ep in ['income-statement', 'balance-sheet-statement', 'cash-flow-statement', 'key-metrics', 'ratios']:
                res, _ = client.fetch_financial(ep, self._symbol)
                if res: data[f"{ep}_annual"] = res
            
            res, _ = client.fetch_historical(self._symbol)
            if res: data['historical'] = res
            
            # 2. 宏观数据
            macro = self._fetch_macro_data()
            data['_macro'] = macro.to_dict()
            self.signals.macro_done.emit(macro.to_dict())
            
            # 3. 构建 Payload
            data['_ai_payload'] = {
                'symbol': self._symbol,
                'valuation_menu': {},
                'price_anchors': {},
                'forensic_audit': {},
                'macro_alignment': macro.to_dict() # ★ 关键修复: 注入宏观数据
            }
            
            # ★ 强制注入股价 (防止 N/A)
            quote_data = safe_list_get(data.get('quote'), 0, {})
            current_price = safe_float(quote_data.get('price'), 0.0)
            
            data['_ai_payload']['valuation_menu']['current_price'] = current_price
            data['_ai_payload']['valuation_menu']['current_price_display'] = fmt_number(current_price, 2, '$')
            data['_ai_payload']['price_anchors']['current_price'] = current_price
            
            # 4. 执行估值
            try:
                eng = ValuationEngine(data)
                res = eng.run()
                
                vm = data['_ai_payload']['valuation_menu']
                vm['epv_ps_display'] = fmt_number(res.epv, 2, '$')
                vm['dcf_ps_display'] = fmt_number(res.dcf, 2, '$')
                
                pa = data['_ai_payload']['price_anchors']
                pa['striking_price'] = res.striking_price # 供雷达图使用
                pa['striking_price_display'] = fmt_number(res.striking_price, 2, '$')
                pa['trap_price'] = res.trap_price         # 供雷达图使用
                pa['trap_price_display'] = fmt_number(res.trap_price, 2, '$')
                
                data['_ai_payload']['forensic_audit'] = asdict(res.forensic_audit)
                
                self.signals.log.emit(f"✓ 计算完成: WACC={res.forensic_audit.wacc:.1%}")
            except Exception as e:
                self.signals.log.emit(f"✗ 估值失败: {e}")
            
            client.close()
            self.signals.completed.emit(data, self.summary.to_dict())
            
        except Exception as e:
            self.signals.error.emit(str(e))

    def _fetch_macro_data(self) -> MacroData:
        # 简化的宏观抓取逻辑
        macro = MacroData(timestamp=datetime.now().isoformat())
        if not self._fred_key: return macro
        try:
            resp = requests.get("https://api.stlouisfed.org/fred/series/observations", params={
                'series_id': 'GS10', 'api_key': self._fred_key, 'file_type': 'json', 'limit': 1, 'sort_order': 'desc'
            }, timeout=5)
            if resp.status_code == 200:
                val = safe_float(resp.json().get('observations', [{}])[0].get('value'), 0.0)
                macro.treasury_10y = val
                macro.treasury_10y_display = f"{val:.2f}%"
        except: pass
        return macro