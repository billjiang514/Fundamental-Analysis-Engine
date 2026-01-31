"""
RationalInvest 算法逻辑模块 - v3.0 修正版
"""

from .valuation_engine import (
    ValuationEngine,
    ValuationResult,
    ForensicAuditResult,  # 新增核心类
    # --- 兼容性空壳 (必须与 valuation_engine.py 底部保持一致) ---
    HealthMetrics,
    NAVResult,
    EPVResult,
    DCFResult,
    InsiderAnalysis,
    ScoreBreakdown,
    TradingSignals,       # 注意：是复数 Signals
    FCFAnalysis,
    QualityScore,
    RiskAnalysis
)

__all__ = [
    'ValuationEngine',
    'ValuationResult',
    'ForensicAuditResult',
    'HealthMetrics',
    'NAVResult',
    'EPVResult',
    'DCFResult',
    'InsiderAnalysis',
    'ScoreBreakdown',
    'TradingSignals',
    'FCFAnalysis',
    'QualityScore',
    'RiskAnalysis'
]