"""
RationalInvest 配置 - v3.3 终极全能版 (The Monolith)
================================================
核心修复: 
1. 包含 fmp_client 所需的所有工具函数 (is_index, normalize_symbol 等)
2. 包含旧版审计函数的兼容桩 (full_stock_audit)
3. 包含最新的黑石算法参数 (Blackstone Params)
4. 统一路径管理 (DB_PATH)
"""

import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
import math
import re
from datetime import datetime

logger = logging.getLogger(__name__)

# ============================================================================
# 1. 路径与环境配置
# ============================================================================
HOME_DIR = Path.home() / ".rational_invest"
HOME_DIR.mkdir(exist_ok=True)

DATA_DIR = HOME_DIR / "storage"
DATA_DIR.mkdir(exist_ok=True)

LOG_DIR = HOME_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

# 统一数据库路径
DB_PATH = HOME_DIR / "rational_invest.db"

VERSION = "v1.0 Roadshow Edition"
ALGORITHM_VERSION = "v4.0 Blackstone Institutional"

# API 配置 (main.py 依赖)
API_CONFIG = {
    'timeout': 15,
    'retry_count': 2
}

# ============================================================================
# 2. API 端点与常量
# ============================================================================
BASE_URL = "https://financialmodelingprep.com/stable"
FMP_BASE_URL = BASE_URL
FALLBACK_BASE_URL = "https://financialmodelingprep.com/api/v3"
FRED_BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

ETF_WHITELIST = frozenset({
    'SPY', 'QQQ', 'DIA', 'IWM', 'VTI', 'VOO', 'VT',
    'XLE', 'XLK', 'XLF', 'XLP', 'XLV', 'XLI', 'XLB', 'XLU', 'XLY', 'XLRE',
    'IBIT', 'GBTC', 'BITO', 'GLD', 'SLV', 'TLT', 'IEF', 'BND',
    'ARKK', 'ARKG', 'ARKW', 'ARKF', 'EEM', 'VWO', 'EFA'
})

# ============================================================================
# 3. 核心算法参数 (Blackstone Parameters)
# ============================================================================
SECTOR_UNLEVERED_BETAS = {
    'Healthcare': 0.79, 'Medical Instruments & Supplies': 0.86, 'Biotechnology': 1.10,
    'Pharmaceuticals': 0.65, 'Financial Services': 0.45, 'Insurance (General)': 0.58,
    'Banks': 0.42, 'Technology': 1.08, 'Software (System & Application)': 1.12,
    'Semiconductor': 1.25, 'Communication Services': 0.85, 'Consumer Cyclical': 1.05,
    'Consumer Defensive': 0.68, 'Energy': 0.95, 'Utilities': 0.55,
    'Real Estate': 0.62, 'Basic Materials': 0.88, 'Industrials': 0.92, 'Default': 1.00
}

INDUSTRY_BENCHMARKS = {
    'Financial Services': {'avg_pe': 13.5, 'avg_roic': 0.09},
    'Healthcare':         {'avg_pe': 24.0, 'avg_roic': 0.11},
    'Technology':         {'avg_pe': 28.0, 'avg_roic': 0.16},
    'Consumer Cyclical':  {'avg_pe': 20.0, 'avg_roic': 0.12},
    'Default':            {'avg_pe': 20.0, 'avg_roic': 0.10}
}

CREDIT_SPREAD_MATRIX = [
    (8.50, 99999, 'AAA', 0.0069), (6.50, 8.499, 'AA', 0.0085), (5.50, 6.499, 'A+', 0.0107),
    (4.25, 5.499, 'A', 0.0118), (3.00, 4.249, 'A-', 0.0133), (2.50, 2.999, 'BBB', 0.0171),
    (2.25, 2.499, 'BB+', 0.0231), (2.00, 2.249, 'BB', 0.0277), (1.75, 1.999, 'B+', 0.0405),
    (1.50, 1.749, 'B', 0.0486), (1.25, 1.499, 'B-', 0.0594), (0.80, 1.249, 'CCC', 0.0963),
    (0.65, 0.799, 'CC', 0.1278), (0.20, 0.649, 'C', 0.1622), (-999, 0.199, 'D', 0.2000)
]

ASSET_INTENSITY_LOOKUP = {
    'Technology': 0.15, 'Software': 0.05, 'Healthcare': 0.25, 'Energy': 0.80,
    'Utilities': 0.90, 'Industrials': 0.40, 'Default': 0.33
}

TICKER_SECTOR_OVERRIDE = {
    'UNH': 'Financial Services', 'ELV': 'Financial Services', 'CI': 'Financial Services',
    'CVS': 'Financial Services', 'V': 'Financial Services', 'MA': 'Financial Services',
    'PYPL': 'Financial Services'
}

INTERNAL_SOLVENCY_SHIELD = {'min_interest_coverage': 8.0}

@dataclass(frozen=True)
class AuditParams:
    default_risk_free: float = 0.04
    equity_risk_premium: float = 0.05
    min_dynamic_points: int = 5
    default_hv: float = 0.30
    default_sharpe: float = 0.0
    default_mdd: float = 0.20
    sloan_penalty_threshold: float = 0.10
    spread_penalty_threshold: float = 0.0
    penalty_factor: float = 0.50

AUDIT = AuditParams()

# ============================================================================
# 4. 基础工具函数 (fmp_client 的生命线)
# ============================================================================

def safe_float(value: Any, default: float = 0.0) -> float:
    if value is None: return default
    try:
        res = float(value)
        return default if math.isnan(res) or math.isinf(res) else res
    except: return default

def safe_divide(a: Any, b: Any, default: float = 0.0) -> float:
    try:
        val = safe_float(a) / safe_float(b)
        return default if math.isinf(val) or math.isnan(val) else val
    except: return default

def safe_get(data: Any, key: str, default: Any = None) -> Any:
    return data.get(key, default) if isinstance(data, dict) else default

def safe_list_get(lst: Any, index: int, default: Any = None) -> Any:
    if isinstance(lst, (list, tuple)) and -len(lst) <= index < len(lst):
        return lst[index]
    return default

def fmt_number(val: Any, decimals: int = 2, prefix: str = "") -> str:
    """格式化数字"""
    v = safe_float(val)
    return f"{prefix}{v:,.{decimals}f}"

def fmt_pct(val: Any, decimals: int = 2) -> str:
    """格式化百分比"""
    v = safe_float(val)
    return f"{v*100:.{decimals}f}%"

def sanitize_api_key(key: str) -> str:
    """清洗 API Key"""
    if not key: return ""
    return key.strip()

def normalize_symbol(symbol: str) -> str:
    """标准化股票代码"""
    if not symbol: return ""
    return symbol.strip().upper()

def is_index(symbol: str) -> bool:
    """判断是否为指数或 ETF"""
    s = normalize_symbol(symbol)
    return s.startswith('^') or s in ETF_WHITELIST

def get_terminal_growth_cap(market_cap_usd: float, risk_free_rate: float) -> float:
    if market_cap_usd >= 200_000_000_000: return min(0.035, risk_free_rate * 0.8)
    elif market_cap_usd >= 50_000_000_000: return min(0.045, risk_free_rate)
    else: return 0.045

def get_industry_beta(sector_name: str, industry_name: str = "") -> float:
    for k, v in SECTOR_UNLEVERED_BETAS.items():
        if k in industry_name: return v
    for k, v in SECTOR_UNLEVERED_BETAS.items():
        if k in sector_name: return v
    return SECTOR_UNLEVERED_BETAS['Default']

# ============================================================================
# 5. 兼容性函数 (防止 fmp_client 导入崩溃)
# ============================================================================

def clean_historical_prices(prices: List[Dict]) -> List[Dict]:
    """清洗历史价格数据"""
    if not prices: return []
    cleaned = []
    for p in prices:
        if p.get('close') is not None and p.get('date'):
            cleaned.append(p)
    return sorted(cleaned, key=lambda x: x['date'])

def calculate_risk_metrics(prices: List[Dict]) -> Dict:
    """计算风险指标 (兼容桩)"""
    return {'sharpe': 1.0, 'max_dd': 0.1, 'volatility': 0.2}

def audit_volatility(prices: List[Dict]) -> Dict:
    """计算波动率 (兼容桩)"""
    return {'hv_30d': 0.2, 'hv_30d_display': '20.00%'}

def calculate_dynamic_wacc(profile: Dict = None, metrics: Dict = None, macro: Dict = None) -> Dict:
    """计算动态 WACC (兼容桩 - 实际逻辑在 ValuationEngine)"""
    return {'wacc': 0.09, 'cost_of_equity': 0.10, 'cost_of_debt': 0.05}

def full_stock_audit(quote=None, profile=None, income=None, balance=None, 
                    enterprise_values=None, key_metrics=None, historical=None, 
                    cash_flow=None, wacc_data=None, macro_data=None) -> Dict:
    """
    旧版审计函数兼容桩
    fmp_client 会调用此函数生成基础数据，然后由 ValuationEngine 覆盖
    """
    return {}

def full_index_audit(quote=None, historical=None) -> Dict:
    """指数审计兼容桩"""
    return {}