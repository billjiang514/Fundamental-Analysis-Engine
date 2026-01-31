"""
RationalInvest FRED 客户端 - v1.9 Commander
============================================
抓取宏观经济数据: 10年期美债收益率, CPI

FRED API 文档: https://fred.stlouisfed.org/docs/api/fred/
"""

import logging
import requests
from typing import Optional, Dict, Any, Tuple, List
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

# 常用 FRED 系列代码
FRED_SERIES = {
    'treasury_10y': 'DGS10',      # 10年期美债收益率
    'treasury_2y': 'DGS2',        # 2年期美债收益率
    'cpi': 'CPIAUCSL',            # 消费者价格指数
    'fed_funds': 'FEDFUNDS',      # 联邦基金利率
    'unemployment': 'UNRATE',     # 失业率
    'gdp': 'GDP',                 # GDP
    'sp500': 'SP500',             # S&P 500
    'vix': 'VIXCLS',              # VIX 波动率指数
}

@dataclass
class FREDDataPoint:
    """FRED 数据点"""
    date: str
    value: Optional[float]
    series_id: str

@dataclass
class MacroEnvironment:
    """宏观环境数据"""
    treasury_10y: Optional[float] = None
    treasury_2y: Optional[float] = None
    yield_curve: Optional[float] = None  # 10y - 2y
    cpi_yoy: Optional[float] = None
    fed_funds: Optional[float] = None
    vix: Optional[float] = None
    timestamp: str = ""
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
    
    def to_dict(self) -> Dict:
        return {
            'treasury_10y': f"{self.treasury_10y:.2f}%" if self.treasury_10y else 'N/A',
            'treasury_2y': f"{self.treasury_2y:.2f}%" if self.treasury_2y else 'N/A',
            'yield_curve': f"{self.yield_curve:.2f}%" if self.yield_curve else 'N/A',
            'yield_curve_signal': self._yield_curve_signal(),
            'cpi_yoy': f"{self.cpi_yoy:.1f}%" if self.cpi_yoy else 'N/A',
            'fed_funds': f"{self.fed_funds:.2f}%" if self.fed_funds else 'N/A',
            'vix': f"{self.vix:.1f}" if self.vix else 'N/A',
            'vix_signal': self._vix_signal(),
            'timestamp': self.timestamp,
            'errors': self.errors
        }
    
    def _yield_curve_signal(self) -> str:
        if self.yield_curve is None:
            return 'N/A'
        if self.yield_curve < 0:
            return "倒挂 (衰退警告)"
        elif self.yield_curve < 0.5:
            return "扁平 (谨慎)"
        else:
            return "正常"
    
    def _vix_signal(self) -> str:
        if self.vix is None:
            return 'N/A'
        if self.vix > 30:
            return "高恐慌 (可能是买点)"
        elif self.vix > 20:
            return "偏高"
        else:
            return "平静"


class FREDClient:
    """
    FRED API 客户端
    
    使用方式:
    1. 获取免费 FRED API Key: https://fred.stlouisfed.org/docs/api/api_key.html
    2. 初始化: client = FREDClient(api_key)
    3. 获取数据: data = client.get_macro_environment()
    """
    
    def __init__(self, api_key: str = None):
        self._api_key = api_key
        self._session = requests.Session()
        self._session.headers['User-Agent'] = 'RationalInvest/1.9'
    
    def is_configured(self) -> bool:
        """检查是否配置了 API Key"""
        return bool(self._api_key)
    
    def fetch_series(self, series_id: str, limit: int = 10) -> Tuple[bool, List[FREDDataPoint], Optional[str]]:
        """
        获取 FRED 时间序列数据
        
        Args:
            series_id: FRED 系列 ID (如 'DGS10')
            limit: 获取最近多少条数据
        
        Returns:
            (success, data_points, error_message)
        """
        if not self._api_key:
            return False, [], "FRED API Key 未配置"
        
        try:
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
            
            url = f"{FRED_BASE_URL}?series_id={series_id}&api_key={self._api_key}&file_type=json"
            url += f"&observation_start={start_date}&observation_end={end_date}&sort_order=desc&limit={limit}"
            
            resp = self._session.get(url, timeout=15)
            
            if resp.status_code == 400:
                return False, [], "无效请求 (检查 series_id)"
            elif resp.status_code == 401:
                return False, [], "FRED API Key 无效"
            elif resp.status_code != 200:
                return False, [], f"HTTP {resp.status_code}"
            
            data = resp.json()
            observations = data.get('observations', [])
            
            points = []
            for obs in observations:
                value = obs.get('value', '.')
                if value == '.':
                    value = None
                else:
                    try:
                        value = float(value)
                    except:
                        value = None
                
                points.append(FREDDataPoint(
                    date=obs.get('date', ''),
                    value=value,
                    series_id=series_id
                ))
            
            return True, points, None
            
        except requests.exceptions.Timeout:
            return False, [], "请求超时"
        except requests.exceptions.ConnectionError:
            return False, [], "网络连接失败"
        except Exception as e:
            return False, [], str(e)
    
    def get_latest_value(self, series_id: str) -> Optional[float]:
        """获取最新值"""
        success, points, _ = self.fetch_series(series_id, limit=5)
        if success and points:
            for p in points:
                if p.value is not None:
                    return p.value
        return None
    
    def get_macro_environment(self) -> MacroEnvironment:
        """
        获取完整宏观环境数据
        
        包括:
        - 10年期美债收益率
        - 2年期美债收益率
        - 收益率曲线 (10y - 2y)
        - CPI
        - 联邦基金利率
        - VIX
        """
        env = MacroEnvironment(timestamp=datetime.now().isoformat())
        
        if not self._api_key:
            env.errors.append("FRED API Key 未配置")
            return env
        
        # 10年期美债
        try:
            env.treasury_10y = self.get_latest_value(FRED_SERIES['treasury_10y'])
        except Exception as e:
            env.errors.append(f"10Y Treasury: {e}")
        
        # 2年期美债
        try:
            env.treasury_2y = self.get_latest_value(FRED_SERIES['treasury_2y'])
        except Exception as e:
            env.errors.append(f"2Y Treasury: {e}")
        
        # 收益率曲线
        if env.treasury_10y is not None and env.treasury_2y is not None:
            env.yield_curve = env.treasury_10y - env.treasury_2y
        
        # 联邦基金利率
        try:
            env.fed_funds = self.get_latest_value(FRED_SERIES['fed_funds'])
        except Exception as e:
            env.errors.append(f"Fed Funds: {e}")
        
        # VIX
        try:
            env.vix = self.get_latest_value(FRED_SERIES['vix'])
        except Exception as e:
            env.errors.append(f"VIX: {e}")
        
        # CPI (需要计算同比)
        try:
            success, points, _ = self.fetch_series(FRED_SERIES['cpi'], limit=15)
            if success and len(points) >= 13:
                current = points[0].value
                year_ago = points[12].value
                if current and year_ago:
                    env.cpi_yoy = ((current - year_ago) / year_ago) * 100
        except Exception as e:
            env.errors.append(f"CPI: {e}")
        
        return env


# ============================================================================
# 工厂函数
# ============================================================================

_fred_client = None

def get_fred_client(api_key: str = None) -> FREDClient:
    """获取 FRED 客户端单例"""
    global _fred_client
    if _fred_client is None or api_key:
        _fred_client = FREDClient(api_key)
    return _fred_client


if __name__ == "__main__":
    print("FRED Client v1.9 Commander")
    print(f"Available series: {list(FRED_SERIES.keys())}")
    
    # 无 API Key 测试
    client = FREDClient()
    assert not client.is_configured()
    print("✓ No API Key test passed")
