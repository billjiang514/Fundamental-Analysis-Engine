#!/usr/bin/env python3
"""
RationalInvest 算法内核测试脚本
================================

本脚本演示完整的数据流程：
1. 从 FMP API 获取原始数据
2. 使用估值引擎进行分析
3. 将结果存储到 SQLite 数据库

使用方法:
    python test_logic.py AAPL           # 分析单个股票
    python test_logic.py AAPL MSFT GOOG # 分析多个股票
    python test_logic.py --demo         # 使用模拟数据测试 (无需 API Key)
"""

import sys
import json
import logging
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from config import ALGORITHM_VERSION

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# 模拟数据 (用于无 API Key 时测试)
# ============================================================================

def generate_demo_data(symbol: str = "DEMO") -> Dict[str, Any]:
    """
    生成模拟的 FMP API 数据，用于测试算法逻辑
    """
    return {
        'profile': {
            'data': [{
                'symbol': symbol,
                'companyName': f'{symbol} Demo Corporation',
                'sector': 'Technology',
                'industry': 'Software',
                'beta': 1.15,
            }]
        },
        'quote': {
            'data': [{
                'symbol': symbol,
                'price': 150.00,
                'sharesOutstanding': 1_000_000_000,
            }]
        },
        'income-statement_annual': {
            'data': [
                # 最新年度 (Y0)
                {
                    'date': '2024-12-31',
                    'revenue': 100_000_000_000,
                    'netIncome': 15_000_000_000,
                    'operatingIncome': 20_000_000_000,
                    'ebitda': 25_000_000_000,
                    'interestExpense': 1_000_000_000,
                    'incomeTaxExpense': 4_000_000_000,
                    'incomeBeforeTax': 19_000_000_000,
                },
                # Y-1
                {
                    'date': '2023-12-31',
                    'revenue': 90_000_000_000,
                    'netIncome': 13_000_000_000,
                    'operatingIncome': 17_000_000_000,
                    'ebitda': 22_000_000_000,
                    'interestExpense': 1_100_000_000,
                    'incomeTaxExpense': 3_500_000_000,
                    'incomeBeforeTax': 16_500_000_000,
                },
                # Y-2
                {
                    'date': '2022-12-31',
                    'revenue': 85_000_000_000,
                    'netIncome': 12_000_000_000,
                    'operatingIncome': 16_000_000_000,
                    'ebitda': 20_000_000_000,
                    'interestExpense': 1_200_000_000,
                    'incomeTaxExpense': 3_200_000_000,
                    'incomeBeforeTax': 15_200_000_000,
                },
                # Y-3
                {
                    'date': '2021-12-31',
                    'revenue': 80_000_000_000,
                    'netIncome': 11_000_000_000,
                    'operatingIncome': 14_000_000_000,
                    'ebitda': 18_000_000_000,
                    'interestExpense': 1_000_000_000,
                    'incomeTaxExpense': 2_900_000_000,
                    'incomeBeforeTax': 13_900_000_000,
                },
                # Y-4
                {
                    'date': '2020-12-31',
                    'revenue': 75_000_000_000,
                    'netIncome': 10_000_000_000,
                    'operatingIncome': 13_000_000_000,
                    'ebitda': 17_000_000_000,
                    'interestExpense': 900_000_000,
                    'incomeTaxExpense': 2_700_000_000,
                    'incomeBeforeTax': 12_900_000_000,
                },
            ]
        },
        'balance-sheet-statement_annual': {
            'data': [
                {
                    'date': '2024-12-31',
                    'cashAndCashEquivalents': 20_000_000_000,
                    'shortTermInvestments': 10_000_000_000,
                    'netReceivables': 15_000_000_000,
                    'inventory': 5_000_000_000,
                    'propertyPlantEquipmentNet': 30_000_000_000,
                    'goodwill': 8_000_000_000,
                    'intangibleAssets': 5_000_000_000,
                    'totalAssets': 120_000_000_000,
                    'totalLiabilities': 50_000_000_000,
                    'totalStockholdersEquity': 70_000_000_000,
                    'totalDebt': 20_000_000_000,
                    'longTermDebt': 15_000_000_000,
                    'shortTermDebt': 5_000_000_000,
                    'capitalLeaseObligations': 2_000_000_000,
                },
                {
                    'date': '2023-12-31',
                    'cashAndCashEquivalents': 18_000_000_000,
                    'shortTermInvestments': 9_000_000_000,
                    'netReceivables': 13_000_000_000,
                    'inventory': 4_500_000_000,
                    'propertyPlantEquipmentNet': 28_000_000_000,
                    'goodwill': 8_000_000_000,
                    'intangibleAssets': 5_500_000_000,
                    'totalAssets': 110_000_000_000,
                    'totalLiabilities': 45_000_000_000,
                    'totalStockholdersEquity': 65_000_000_000,
                    'totalDebt': 18_000_000_000,
                    'longTermDebt': 14_000_000_000,
                    'shortTermDebt': 4_000_000_000,
                    'capitalLeaseObligations': 1_800_000_000,
                },
                {
                    'date': '2022-12-31',
                    'cashAndCashEquivalents': 16_000_000_000,
                    'shortTermInvestments': 8_000_000_000,
                    'netReceivables': 12_000_000_000,
                    'inventory': 4_000_000_000,
                    'propertyPlantEquipmentNet': 26_000_000_000,
                    'goodwill': 7_500_000_000,
                    'intangibleAssets': 5_000_000_000,
                    'totalAssets': 100_000_000_000,
                    'totalLiabilities': 40_000_000_000,
                    'totalStockholdersEquity': 60_000_000_000,
                    'totalDebt': 16_000_000_000,
                    'longTermDebt': 12_000_000_000,
                    'shortTermDebt': 4_000_000_000,
                    'capitalLeaseObligations': 1_600_000_000,
                },
                {
                    'date': '2021-12-31',
                    'cashAndCashEquivalents': 14_000_000_000,
                    'shortTermInvestments': 7_000_000_000,
                    'netReceivables': 11_000_000_000,
                    'inventory': 3_500_000_000,
                    'propertyPlantEquipmentNet': 24_000_000_000,
                    'goodwill': 7_000_000_000,
                    'intangibleAssets': 4_500_000_000,
                    'totalAssets': 90_000_000_000,
                    'totalLiabilities': 35_000_000_000,
                    'totalStockholdersEquity': 55_000_000_000,
                    'totalDebt': 14_000_000_000,
                    'longTermDebt': 10_000_000_000,
                    'shortTermDebt': 4_000_000_000,
                    'capitalLeaseObligations': 1_400_000_000,
                },
                {
                    'date': '2020-12-31',
                    'cashAndCashEquivalents': 12_000_000_000,
                    'shortTermInvestments': 6_000_000_000,
                    'netReceivables': 10_000_000_000,
                    'inventory': 3_000_000_000,
                    'propertyPlantEquipmentNet': 22_000_000_000,
                    'goodwill': 6_500_000_000,
                    'intangibleAssets': 4_000_000_000,
                    'totalAssets': 80_000_000_000,
                    'totalLiabilities': 30_000_000_000,
                    'totalStockholdersEquity': 50_000_000_000,
                    'totalDebt': 12_000_000_000,
                    'longTermDebt': 8_000_000_000,
                    'shortTermDebt': 4_000_000_000,
                    'capitalLeaseObligations': 1_200_000_000,
                },
            ]
        },
        'cash-flow-statement_annual': {
            'data': [
                {
                    'date': '2024-12-31',
                    'operatingCashFlow': 22_000_000_000,
                    'capitalExpenditure': -8_000_000_000,
                    'freeCashFlow': 14_000_000_000,
                    'depreciationAndAmortization': 5_000_000_000,
                },
                {
                    'date': '2023-12-31',
                    'operatingCashFlow': 19_000_000_000,
                    'capitalExpenditure': -7_000_000_000,
                    'freeCashFlow': 12_000_000_000,
                    'depreciationAndAmortization': 4_500_000_000,
                },
                {
                    'date': '2022-12-31',
                    'operatingCashFlow': 17_000_000_000,
                    'capitalExpenditure': -6_500_000_000,
                    'freeCashFlow': 10_500_000_000,
                    'depreciationAndAmortization': 4_000_000_000,
                },
                {
                    'date': '2021-12-31',
                    'operatingCashFlow': 15_000_000_000,
                    'capitalExpenditure': -6_000_000_000,
                    'freeCashFlow': 9_000_000_000,
                    'depreciationAndAmortization': 3_500_000_000,
                },
                {
                    'date': '2020-12-31',
                    'operatingCashFlow': 14_000_000_000,
                    'capitalExpenditure': -5_500_000_000,
                    'freeCashFlow': 8_500_000_000,
                    'depreciationAndAmortization': 3_000_000_000,
                },
            ]
        },
        'ratios_annual': {
            'data': [
                {
                    'date': '2024-12-31',
                    'returnOnEquity': 0.21,
                    'returnOnCapitalEmployed': 0.18,
                    'interestCoverage': 20.0,
                    'debtEquityRatio': 0.28,
                    'assetTurnover': 0.83,
                },
                {
                    'date': '2023-12-31',
                    'returnOnEquity': 0.20,
                    'returnOnCapitalEmployed': 0.17,
                    'interestCoverage': 15.5,
                    'debtEquityRatio': 0.27,
                    'assetTurnover': 0.82,
                },
                {
                    'date': '2022-12-31',
                    'returnOnEquity': 0.20,
                    'returnOnCapitalEmployed': 0.16,
                    'interestCoverage': 13.3,
                    'debtEquityRatio': 0.26,
                    'assetTurnover': 0.85,
                },
                {
                    'date': '2021-12-31',
                    'returnOnEquity': 0.20,
                    'returnOnCapitalEmployed': 0.15,
                    'interestCoverage': 14.0,
                    'debtEquityRatio': 0.25,
                    'assetTurnover': 0.88,
                },
                {
                    'date': '2020-12-31',
                    'returnOnEquity': 0.20,
                    'returnOnCapitalEmployed': 0.16,
                    'interestCoverage': 14.4,
                    'debtEquityRatio': 0.24,
                    'assetTurnover': 0.93,
                },
            ]
        },
        'key-metrics_annual': {
            'data': [
                {
                    'date': '2024-12-31',
                    'operatingLeaseLiabilities': 2_000_000_000,
                    'weightedAverageSharesOutstanding': 1_000_000_000,
                },
            ]
        },
        'insider-trading': {
            'data': [
                # 有效买入
                {
                    'transactionDate': '2024-11-15',
                    'transactionType': 'P',
                    'transactionDescription': 'Open Market Purchase',
                    'reportingName': 'CEO John Smith',
                    'price': 145.00,
                    'securitiesTransacted': 10000,
                },
                {
                    'transactionDate': '2024-10-20',
                    'transactionType': 'P',
                    'transactionDescription': 'Open Market Purchase',
                    'reportingName': 'Director Jane Doe',
                    'price': 140.00,
                    'securitiesTransacted': 5000,
                },
                # 应被过滤的交易 (10b5-1 计划)
                {
                    'transactionDate': '2024-09-15',
                    'transactionType': 'S',
                    'transactionDescription': 'Sale pursuant to 10b5-1 plan',
                    'reportingName': 'CFO Bob Johnson',
                    'price': 155.00,
                    'securitiesTransacted': 20000,
                },
                # 应被过滤的交易 (Automatic)
                {
                    'transactionDate': '2024-08-10',
                    'transactionType': 'S',
                    'transactionDescription': 'Automatic Sell for Tax Purposes',
                    'reportingName': 'VP Alice Williams',
                    'price': 152.00,
                    'securitiesTransacted': 3000,
                },
            ]
        },
        '_meta': {
            'symbol': symbol,
            'fetched_at': datetime.now().isoformat(),
            'raw_data_ids': [1, 2, 3, 4, 5, 6, 7, 8],
            'demo_mode': True,
        }
    }


# ============================================================================
# 结果格式化输出
# ============================================================================

def print_valuation_report(result) -> None:
    """打印格式化的估值报告"""
    
    print()
    print("╔" + "═" * 78 + "╗")
    print("║" + f" RationalInvest 估值报告 - {result.symbol}".ljust(78) + "║")
    print("╠" + "═" * 78 + "╣")
    
    # 基础信息
    print("║" + f" 公司名称: {result.company_name[:40]}".ljust(78) + "║")
    print("║" + f" 行业: {result.sector} / {result.industry}".ljust(78) + "║")
    print("║" + f" 分析时间: {result.computed_at}".ljust(78) + "║")
    print("║" + f" 算法版本: {result.algorithm_version}".ljust(78) + "║")
    print("║" + f" 数据置信度: {result.confidence_level.value} ({result.data_completeness:.1%})".ljust(78) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【核心估值指标】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    # 估值核心
    nav = result.nav_result.nav_per_share
    epv = result.epv_result.epv_per_share
    price = result.trading_signals.current_price
    intrinsic = result.trading_signals.intrinsic_value
    
    nav_str = f"${nav:.2f}" if nav else "N/A"
    epv_str = f"${epv:.2f}" if epv else "N/A"
    price_str = f"${price:.2f}" if price else "N/A"
    intrinsic_str = f"${intrinsic:.2f}" if intrinsic else "N/A"
    
    print("║" + f"   NAV/股: {nav_str}".ljust(38) + f"EPV/股: {epv_str}".ljust(40) + "║")
    print("║" + f"   当前股价: {price_str}".ljust(38) + f"内在价值: {intrinsic_str}".ljust(40) + "║")
    print("║" + f"   估值锚点: {result.trading_signals.valuation_basis}".ljust(78) + "║")
    
    if result.trading_signals.margin_of_safety is not None:
        mos = result.trading_signals.margin_of_safety
        print("║" + f"   安全边际: {mos:.1%}".ljust(78) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【财务健康度】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    # 财务健康
    roe_str = f"{result.health_metrics.roe_5y_avg:.1%}" if result.health_metrics.roe_5y_avg else "N/A"
    fcf_str = f"{result.health_metrics.fcf_ni_ratio_avg:.1%}" if result.health_metrics.fcf_ni_ratio_avg else "N/A"
    ic_str = f"{result.health_metrics.interest_coverage:.1f}x" if result.health_metrics.interest_coverage and result.health_metrics.interest_coverage != float('inf') else "无息负债"
    
    print("║" + f"   ROE (5Y Avg): {roe_str}".ljust(38) + f"趋势: {result.health_metrics.roe_trend}".ljust(40) + "║")
    print("║" + f"   FCF/NI 比率: {fcf_str}".ljust(38) + f"评级: {result.health_metrics.fcf_quality_grade}".ljust(40) + "║")
    print("║" + f"   利息保障倍数: {ic_str}".ljust(38) + f"风险: {result.health_metrics.interest_coverage_risk.value}".ljust(40) + "║")
    
    if result.health_metrics.roic_mean:
        roic_str = f"{result.health_metrics.roic_mean:.1%}"
        cv_str = f"{result.health_metrics.roic_cv:.2f}" if result.health_metrics.roic_cv else "N/A"
        print("║" + f"   ROIC (5Y Avg): {roic_str}".ljust(38) + f"变异系数: {cv_str}".ljust(40) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【综合评分】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    # 评分
    score = result.score_breakdown
    
    # 进度条
    filled = int(score.total_score / 100 * 40)
    bar = "█" * filled + "░" * (40 - filled)
    print("║" + f"   [{bar}] {score.total_score:.1f}/100".ljust(78) + "║")
    print("║" + "".ljust(78) + "║")
    print("║" + f"   安全边际 (40%): {score.score_a:.0f}".ljust(38) + f"ROIC稳定 (30%): {score.score_b:.0f}".ljust(40) + "║")
    print("║" + f"   负债结构 (20%): {score.score_c:.0f}".ljust(38) + f"内幕交易 (10%): {score.score_d:.0f}".ljust(40) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【交易参考】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    # 交易信号
    signals = result.trading_signals
    buy_str = f"${signals.buy_target:.2f}" if signals.buy_target else "N/A"
    sell_str = f"${signals.sell_target:.2f}" if signals.sell_target else "N/A"
    
    print("║" + f"   建仓价位 (Buy):  {buy_str}".ljust(78) + "║")
    print("║" + f"   止盈价位 (Sell): {sell_str}".ljust(78) + "║")
    print("║" + f"   当前信号: {signals.signal.value}".ljust(78) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【期权策略建议】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    print("║" + f"   策略: {signals.option_strategy}".ljust(78) + "║")
    if signals.option_details:
        for line in signals.option_details.split('\n'):
            print("║" + f"   {line}".ljust(78) + "║")
    
    print("╠" + "═" * 78 + "╣")
    print("║" + " 【内幕交易分析 (MOD-001 过滤后)】".ljust(76) + "║")
    print("╠" + "─" * 78 + "╣")
    
    insider = result.insider_analysis
    print("║" + f"   有效交易: {insider.valid_transactions} 笔".ljust(38) + f"被过滤: {insider.filtered_transactions} 笔".ljust(40) + "║")
    print("║" + f"   净买入金额: ${insider.net_value:,.0f}".ljust(78) + "║")
    if insider.has_executive_signal:
        print("║" + f"   ⭐ CEO/CFO 大额净买入信号 (>${insider.executive_net_buy:,.0f})".ljust(78) + "║")
    
    # 警告信息
    if result.warnings:
        print("╠" + "═" * 78 + "╣")
        print("║" + " 【警告】".ljust(76) + "║")
        print("╠" + "─" * 78 + "╣")
        for warning in result.warnings[:5]:  # 最多显示5条
            print("║" + f"   ⚠ {warning[:70]}".ljust(78) + "║")
    
    print("╚" + "═" * 78 + "╝")
    print()


# ============================================================================
# 使用真实 API 获取数据并分析
# ============================================================================

def analyze_with_api(symbol: str) -> Optional[Dict]:
    """
    使用真实的 FMP API 获取数据并进行估值分析
    
    Returns:
        估值结果字典，失败返回 None
    """
    from utils.crypto import CredentialManager
    from data.fmp_client import FMPClient, EndpointType
    from storage.storage_manager import get_storage
    from logic.valuation_engine import ValuationEngine, result_to_dict
    
    # 获取 API Key
    cred_manager = CredentialManager()
    api_key = cred_manager.get_key('FMP')
    
    if not api_key:
        logger.error("FMP API Key 未配置")
        logger.info("请运行: python main.py --setup")
        return None
    
    # 创建客户端
    client = FMPClient(api_key)
    storage = get_storage()
    
    logger.info(f"开始获取 {symbol} 的财务数据...")
    
    # 获取所有必需数据
    raw_data = {}
    raw_ids = []
    
    # 定义需要获取的端点
    endpoints = [
        ('profile', client.get_profile, {}),
        ('quote', client.get_quote, {}),
        ('income-statement_annual', client.get_income_statement, {'period': 'annual', 'limit': 5}),
        ('balance-sheet-statement_annual', client.get_balance_sheet, {'period': 'annual', 'limit': 5}),
        ('cash-flow-statement_annual', client.get_cash_flow, {'period': 'annual', 'limit': 5}),
        ('ratios_annual', client.get_ratios, {'period': 'annual', 'limit': 5}),
        ('key-metrics_annual', client.get_key_metrics, {'period': 'annual', 'limit': 5}),
        ('income-statement_quarter', client.get_income_statement, {'period': 'quarter', 'limit': 8}),
        ('insider-trading', client.get_insider_trading, {'limit': 100}),
    ]
    
    for key, method, kwargs in endpoints:
        logger.info(f"  获取 {key}...")
        response = method(symbol, **kwargs)
        
        if response.success:
            raw_data[key] = {'data': response.data}
            
            # 存储原始数据
            period = kwargs.get('period')
            raw_id = storage.store_raw_response(
                symbol=symbol,
                endpoint=key,
                data=response.data,
                period=period
            )
            raw_ids.append(raw_id)
        else:
            logger.warning(f"  {key} 获取失败: {response.error}")
    
    if not raw_data:
        logger.error("无法获取任何数据")
        return None
    
    # 添加元数据
    raw_data['_meta'] = {
        'symbol': symbol,
        'fetched_at': datetime.now().isoformat(),
        'raw_data_ids': raw_ids,
    }
    
    # 运行估值引擎
    logger.info(f"运行估值分析...")
    engine = ValuationEngine(raw_data, raw_ids)
    result = engine.run()
    
    # 打印报告
    print_valuation_report(result)
    
    # 存储计算结果
    metrics_dict = result_to_dict(result)
    computed_id = storage.store_computed_metrics(
        symbol=symbol,
        metrics=metrics_dict,
        raw_data_ids=raw_ids,
        computation_log=result.computation_log,
        warnings=result.warnings
    )
    
    logger.info(f"结果已存储 (ID: {computed_id})")
    
    return metrics_dict


# ============================================================================
# Demo 模式
# ============================================================================

def run_demo():
    """使用模拟数据运行 Demo"""
    from logic.valuation_engine import ValuationEngine
    from storage.storage_manager import get_storage
    
    print()
    print("=" * 60)
    print("  RationalInvest Demo 模式")
    print("  (使用模拟数据，无需 API Key)")
    print("=" * 60)
    print()
    
    # 生成模拟数据
    demo_data = generate_demo_data("DEMO")
    
    # 运行估值引擎
    engine = ValuationEngine(demo_data, [])
    result = engine.run()
    
    # 打印报告
    print_valuation_report(result)
    
    # 存储到数据库
    storage = get_storage()
    from logic.valuation_engine import result_to_dict
    
    metrics_dict = result_to_dict(result)
    computed_id = storage.store_computed_metrics(
        symbol="DEMO",
        metrics=metrics_dict,
        raw_data_ids=[],
        computation_log=result.computation_log,
        warnings=result.warnings
    )
    
    print(f"Demo 结果已存储到数据库 (ID: {computed_id})")
    print()
    
    # 验证算法逻辑
    print("=" * 60)
    print("  算法逻辑验证")
    print("=" * 60)
    print()
    
    # MOD-002 验证
    print("MOD-002 - 3年滚动平均营收增长率:")
    print(f"  计算值: {result.epv_result.revenue_growth_3y_avg:.2%}" if result.epv_result.revenue_growth_3y_avg else "  N/A")
    print(f"  维护性 CAPEX: ${result.epv_result.maintenance_capex:,.0f}" if result.epv_result.maintenance_capex else "  N/A")
    print()
    
    # MOD-003 验证
    print("MOD-003 - Franchise Value 逻辑:")
    print(f"  NAV/股: ${result.nav_result.nav_per_share:.2f}" if result.nav_result.nav_per_share else "  N/A")
    print(f"  EPV/股: ${result.epv_result.epv_per_share:.2f}" if result.epv_result.epv_per_share else "  N/A")
    print(f"  内在价值: ${result.trading_signals.intrinsic_value:.2f}" if result.trading_signals.intrinsic_value else "  N/A")
    print(f"  估值依据: {result.trading_signals.valuation_basis}")
    print()
    
    # MOD-001 验证
    print("MOD-001 - 内幕交易过滤:")
    print(f"  有效交易: {result.insider_analysis.valid_transactions} 笔")
    print(f"  被过滤交易: {result.insider_analysis.filtered_transactions} 笔")
    print(f"  净买入: ${result.insider_analysis.net_value:,.0f}")
    print(f"  高管信号: {'是' if result.insider_analysis.has_executive_signal else '否'}")
    print()
    
    # MOD-004 验证
    print("MOD-004 - 经营租赁负债:")
    print(f"  已计入: ${result.nav_result.operating_lease_liabilities:,.0f}")
    print()
    
    return True


# ============================================================================
# 主函数
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='RationalInvest 估值引擎测试'
    )
    parser.add_argument(
        'symbols',
        nargs='*',
        help='要分析的股票代码 (如: AAPL MSFT GOOG)'
    )
    parser.add_argument(
        '--demo',
        action='store_true',
        help='使用模拟数据运行 Demo (无需 API Key)'
    )
    parser.add_argument(
        '--json',
        action='store_true',
        help='以 JSON 格式输出结果'
    )
    
    args = parser.parse_args()
    
    # Demo 模式
    if args.demo or not args.symbols:
        run_demo()
        return 0
    
    # 真实 API 模式
    print()
    print("=" * 60)
    print(f"  RationalInvest 估值分析")
    print(f"  算法版本: {ALGORITHM_VERSION}")
    print("=" * 60)
    print()
    
    results = {}
    
    for symbol in args.symbols:
        symbol = symbol.upper()
        print(f"分析股票: {symbol}")
        print("-" * 40)
        
        result = analyze_with_api(symbol)
        if result:
            results[symbol] = result
        
        print()
    
    # JSON 输出
    if args.json and results:
        print("\nJSON 输出:")
        print(json.dumps(results, indent=2, default=str))
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
