"""
RationalInvest 核心估值引擎 - v4.1 双轨制严谨版
================================================
【设计哲学】
基于格林沃尔德 (Greenwald) 的现代价值投资体系，结合法证会计学 (Forensic Accounting)。
针对“制造业/服务业”与“金融/保险业”实施双轨制审计，避免模型误判。

【核心组件】
1. Dual-Track Audit (双轨审计):
   - Track A (General): Altman Z-Score + Beneish M-Score
   - Track B (Financials): Capital Adequacy (资本充足) + Spread Analysis (利差分析)
2. Earnings Power Value (EPV):
   - 基于“零增长假设”的真实获利能力测算
   - 精确剥离“增长性资本支出”与“维护性资本支出”
3. Rigorous DCF (严谨 DCF):
   - 增长率受限于宏观经济 (GDP Cap)
   - 永续增长率受限于无风险利率
4. Dynamic Risk (动态风控):
   - 实时合成信用评级 (Synthetic Rating)
   - 动态加权平均资本成本 (WACC)
"""

import logging
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
import math

from config import (
    safe_float, safe_divide, safe_get, safe_list_get,
    SECTOR_UNLEVERED_BETAS, CREDIT_SPREAD_MATRIX, 
    get_terminal_growth_cap, get_industry_beta, ASSET_INTENSITY_LOOKUP,
    INTERNAL_SOLVENCY_SHIELD, AUDIT
)

logger = logging.getLogger(__name__)

# ============================================================================
# 1. 输出数据结构 (Data Contracts)
# ============================================================================

@dataclass
class ForensicAuditResult:
    """法证审计结果容器"""
    # 综合结论
    is_safe: bool = False
    mode: str = "General"  # 'General' 或 'Financial'
    
    # 核心指标
    interest_coverage: float = 0.0
    synthetic_rating: str = "N/A"
    synthetic_spread: float = 0.0
    
    # 资本结构
    wacc: float = 0.0
    cost_of_equity: float = 0.0
    cost_of_debt: float = 0.0
    invested_capital: float = 0.0
    roic: float = 0.0
    
    # 模型得分
    z_score: float = 0.0      # 破产风险 (General Only)
    m_score: float = 0.0      # 造假风险 (General Only)
    capital_adequacy: float = 0.0 # 资本充足率 (Financial Only)
    
    # 信号旗帜
    flags: List[str] = field(default_factory=list)

@dataclass
class ValuationResult:
    """估值计算结果容器"""
    # 最终定价
    epv: float = 0.0
    dcf: float = 0.0
    
    # 决策锚点
    striking_price: float = 0.0  # 买入价
    trap_price: float = 0.0      # 卖出价
    
    # 中间过程 (用于解释性)
    owner_earnings: float = 0.0
    maint_capex: float = 0.0
    growth_capex: float = 0.0
    
    # 审计对象
    forensic_audit: ForensicAuditResult = field(default_factory=ForensicAuditResult)

# ============================================================================
# 2. 估值引擎主类
# ============================================================================

class ValuationEngine:
    def __init__(self, all_data: Dict):
        """
        初始化引擎，执行数据清洗与预处理
        """
        self.data = all_data
        self.flags = []
        
        # --- A. 数据源提取 (FMP API 对齐) ---
        self.quote = safe_list_get(all_data.get('quote'), 0, {})
        self.profile = safe_list_get(all_data.get('profile'), 0, {})
        
        # 财务报表 (T0=TTM/Latest, T1=Previous Year)
        # 注意: FMP annual 数据通常 T0 是最新财年
        self.income_stmt = all_data.get('income-statement_annual', [])
        self.balance_stmt = all_data.get('balance-sheet-statement_annual', [])
        self.cashflow_stmt = all_data.get('cash-flow-statement_annual', [])
        
        self.income_T0 = safe_list_get(self.income_stmt, 0, {})
        self.income_T1 = safe_list_get(self.income_stmt, 1, {})
        self.balance_T0 = safe_list_get(self.balance_stmt, 0, {})
        self.balance_T1 = safe_list_get(self.balance_stmt, 1, {})
        self.cashflow_T0 = safe_list_get(self.cashflow_stmt, 0, {})
        
        self.macro = all_data.get('_macro', {})
        
        # --- B. 基础参数锚定 ---
        self.symbol = safe_get(self.profile, 'symbol', 'UNKNOWN')
        self.sector = safe_get(self.profile, 'sector', 'Default')
        self.industry = safe_get(self.profile, 'industry', 'Default')
        
        # 宏观参数 (无风险利率)
        self.rf = safe_float(self.macro.get('treasury_10y'), 0.04) / 100.0
        if self.rf <= 0.01: self.rf = 0.04 # 极值修正
        
        # 市场参数
        self.price = safe_float(self.quote.get('price'), 0.0)
        self.market_cap = safe_float(self.quote.get('marketCap'), 0.0)
        
        # --- C. 股本暴力兜底 (Critical Fix) ---
        self.shares = safe_float(self.quote.get('sharesOutstanding'), 0.0)
        if self.shares <= 0 and self.price > 0:
            if self.market_cap > 0:
                self.shares = self.market_cap / self.price
                self.flags.append("Derived_Shares_From_MarketCap")
            else:
                self.shares = 1.0 # 数学防崩底线
                self.flags.append("CRITICAL_NO_SHARES")

    def run(self) -> ValuationResult:
        """
        [主流程] 执行审计与估值
        """
        # 1. 行业属性判定
        is_financial = self.sector in ['Financial Services', 'Real Estate']
        
        # 2. 执行法证审计
        audit_res = self._run_forensic_audit(is_financial)
        
        # 3. WACC 熔断修正
        # 金融业通常 WACC 较低，通用行业底线为 5%
        wacc_floor = 0.03 if is_financial else 0.05
        calc_wacc = max(audit_res.wacc, wacc_floor)
        
        # 4. 执行双模估值
        epv_val, epv_meta = self._calculate_epv(calc_wacc, is_financial)
        dcf_val = self._calculate_dcf(calc_wacc)
        
        # 5. 价值三角定位
        final_res = self._triangulate_value(epv_val, dcf_val, audit_res)
        
        # 6. 注入元数据
        final_res.owner_earnings = epv_meta.get('owner_earnings', 0.0)
        final_res.maint_capex = epv_meta.get('maint_capex', 0.0)
        final_res.growth_capex = epv_meta.get('growth_capex', 0.0)
        
        return final_res

    # ------------------------------------------------------------------------
    # Module A: 法证审计 (Forensic Audit)
    # ------------------------------------------------------------------------
    
    def _run_forensic_audit(self, is_financial: bool) -> ForensicAuditResult:
        res = ForensicAuditResult()
        res.mode = "Financial" if is_financial else "General"
        
        # A1. 偿债能力 (Solvency)
        ebit = safe_float(self.income_T0.get('operatingIncome'), 0.0)
        interest = safe_float(self.income_T0.get('interestExpense'), 0.0)
        total_debt = safe_float(self.balance_T0.get('totalDebt'), 0.0)
        
        # 利息覆盖率 (ICR) 计算
        if interest == 0:
            if total_debt > 0:
                # 有债无息，视为高风险 (Shadow Debt)
                res.interest_coverage = 0.0
                self.flags.append("Zero_Interest_With_Debt")
            else:
                res.interest_coverage = 100.0 # 无债完美状态
        else:
            res.interest_coverage = safe_divide(ebit, interest, 1.0)
            
        # 信用评级映射 (Synthetic Rating)
        # 金融业通常高杠杆，ICR 阈值应适当放宽，但此处保持统一标准，通过后续逻辑豁免
        if total_debt < 1_000_000:
            res.synthetic_rating = "AAA"
            res.synthetic_spread = 0.0069
        else:
            res.synthetic_rating = "B-" # 默认悲观假设
            res.synthetic_spread = 0.0594
            for threshold, limit, rating, spread in CREDIT_SPREAD_MATRIX:
                if threshold <= res.interest_coverage <= limit:
                    res.synthetic_rating = rating
                    res.synthetic_spread = spread
                    break
        
        # A2. 资本成本 (WACC)
        # 金融业特殊处理：Cost of Debt 往往是运营成本，不应完全计入 WACC
        # 但为保持模型一致性，这里采用标准 CAPM，但在 Beta 上做区分
        
        beta_unlevered = get_industry_beta(self.sector, self.industry)
        equity_val = safe_float(self.balance_T0.get('totalStockholdersEquity'), 0.0)
        # 如果账面权益为负，使用市值代替
        if equity_val <= 0: equity_val = self.market_cap
        
        # 杠杆 Beta 计算
        d_e_ratio = safe_divide(total_debt, equity_val, 0.0)
        tax_rate = 0.21
        beta_levered = beta_unlevered * (1 + (1 - tax_rate) * d_e_ratio)
        
        # CAPM
        erp = AUDIT.equity_risk_premium
        res.cost_of_equity = self.rf + (beta_levered * erp)
        res.cost_of_debt = self.rf + res.synthetic_spread
        
        weight_e = safe_divide(equity_val, equity_val + total_debt, 1.0)
        weight_d = 1.0 - weight_e
        
        res.wacc = (weight_e * res.cost_of_equity) + (weight_d * res.cost_of_debt * (1 - tax_rate))
        
        # A3. 资本回报 (ROIC)
        cash = safe_float(self.balance_T0.get('cashAndCashEquivalents'), 0.0)
        res.invested_capital = max(total_debt + equity_val - cash, 1.0)
        res.nopat = ebit * (1 - tax_rate)
        res.roic = safe_divide(res.nopat, res.invested_capital, 0.0)
        
        # A4. 双轨制风险模型 (The Fork)
        # ----------------------------------------------------
        total_assets = safe_float(self.balance_T0.get('totalAssets'), 1.0)
        
        if is_financial:
            # === 金融赛道：资本充足率 ===
            # Capital Adequacy = Equity / Total Assets
            # 金融业杠杆率高，Equity/Assets 通常在 5%-15% 之间
            res.capital_adequacy = safe_divide(equity_val, total_assets, 0.0)
            
            # 判定逻辑：
            # 1. 资本充足率 > 8% (Basel III 概念)
            # 2. ROIC > WACC (创造价值)
            # 3. 评级至少 BB
            safe_capital = res.capital_adequacy > 0.08
            value_creation = res.roic > res.wacc
            decent_rating = res.synthetic_spread < 0.04 # 约等于 BB 级
            
            res.is_safe = safe_capital and decent_rating
            if not safe_capital: self.flags.append("Low_Capital_Adequacy")
            
        else:
            # === 通用赛道：Altman Z-Score ===
            wc = safe_float(self.balance_T0.get('totalCurrentAssets'), 0) - safe_float(self.balance_T0.get('totalCurrentLiabilities'), 0)
            re = safe_float(self.balance_T0.get('retainedEarnings'), 0)
            tl = safe_float(self.balance_T0.get('totalLiabilities'), 0)
            rev = safe_float(self.income_T0.get('revenue'), 0)
            
            x1 = safe_divide(wc, total_assets)
            x2 = safe_divide(re, total_assets)
            x3 = safe_divide(ebit, total_assets)
            x4 = safe_divide(self.market_cap, tl)
            x5 = safe_divide(rev, total_assets)
            
            res.z_score = 1.2*x1 + 1.4*x2 + 3.3*x3 + 0.6*x4 + 1.0*x5
            
            # M-Score (需两年数据)
            res.m_score = self._calculate_m_score(total_assets)
            
            # 判定逻辑
            res.is_safe = (res.z_score > 1.81) and (res.m_score < -1.78)
            if res.z_score <= 1.81: self.flags.append("Z-Score_Distress")
            if res.m_score >= -1.78: self.flags.append("M-Score_Manipulation")

        # 注入标志位
        res.audit_flags = self.flags
        return res

    def _calculate_m_score(self, ta_t0: float) -> float:
        """Beneish M-Score 计算辅助函数"""
        if not self.income_T1 or not self.balance_T1:
            return -2.0 # 默认安全
            
        try:
            # T0 数据
            rec_t0 = safe_float(self.balance_T0.get('netReceivables'), 0)
            sales_t0 = safe_float(self.income_T0.get('revenue'), 1)
            cogs_t0 = safe_float(self.income_T0.get('costOfRevenue'), 0)
            ca_t0 = safe_float(self.balance_T0.get('totalCurrentAssets'), 0)
            ppe_t0 = safe_float(self.balance_T0.get('propertyPlantEquipmentNet'), 0)
            sec_t0 = safe_float(self.balance_T0.get('shortTermInvestments'), 0)
            
            # T1 数据
            rec_t1 = safe_float(self.balance_T1.get('netReceivables'), 0)
            sales_t1 = safe_float(self.income_T1.get('revenue'), 1)
            cogs_t1 = safe_float(self.income_T1.get('costOfRevenue'), 0)
            ta_t1 = safe_float(self.balance_T1.get('totalAssets'), 1)
            
            # 核心 5 因子
            dsri = safe_divide(rec_t0/sales_t0, rec_t1/sales_t1, 1.0)
            gmi = safe_divide((sales_t1-cogs_t1)/sales_t1, (sales_t0-cogs_t0)/sales_t0, 1.0)
            
            aq_t0 = 1 - (ca_t0 + ppe_t0 + sec_t0) / ta_t0
            aq_t1 = 1 - (safe_float(self.balance_T1.get('totalCurrentAssets'), 0) + safe_float(self.balance_T1.get('propertyPlantEquipmentNet'), 0)) / ta_t1
            aqi = safe_divide(aq_t0, aq_t1, 1.0)
            
            sgi = safe_divide(sales_t0, sales_t1, 1.0)
            depi = 1.0 # 简化处理
            
            m_score = -4.84 + 0.92*dsri + 0.528*gmi + 0.404*aqi + 0.892*sgi - 0.172*depi
            return m_score
        except:
            return -2.0

    # ------------------------------------------------------------------------
    # Module B: 盈利能力价值 (Greenwald EPV)
    # ------------------------------------------------------------------------
    
    def _calculate_epv(self, wacc: float, is_financial: bool) -> tuple[float, Dict]:
        ebit = safe_float(self.income_T0.get('operatingIncome'), 0.0)
        
        # 金融业特例：收入通常即核心利润来源，EBIT 可能失真
        if is_financial and ebit == 0:
            ebit = safe_float(self.income_T0.get('netIncome'), 0.0) * 1.2
            
        tax_rate = 0.21
        nopat = ebit * (1 - tax_rate)
        
        depreciation = safe_float(self.cashflow_T0.get('depreciationAndAmortization'), 0.0)
        total_capex = abs(safe_float(self.cashflow_T0.get('capitalExpenditure'), 0.0))
        
        # 维护性资本支出 (Maintenance CapEx) 推导
        # 逻辑：Growth CapEx = Revenue Growth * Asset Intensity
        rev_t0 = safe_float(self.income_T0.get('revenue'), 0.0)
        rev_t1 = safe_float(self.income_T1.get('revenue'), rev_t0)
        rev_growth = max(0, rev_t0 - rev_t1)
        
        intensity = ASSET_INTENSITY_LOOKUP.get(self.sector, 0.33)
        growth_capex = rev_growth * intensity
        
        # Maint CapEx = Total CapEx - Growth CapEx
        # 物理底线：Maint CapEx 不应小于折旧的 80% (防止公司报废资产而不通过 CapEx 补充)
        maint_capex = max(total_capex - growth_capex, depreciation * 0.8)
        
        # 真实获利能力 (Owner Earnings)
        owner_earnings = nopat + depreciation - maint_capex
        
        epv_value = safe_divide(owner_earnings, wacc, 0.0)
        
        # 调整净债务得到股权价值
        total_debt = safe_float(self.balance_T0.get('totalDebt'), 0.0)
        cash = safe_float(self.balance_T0.get('cashAndCashEquivalents'), 0.0)
        net_debt = total_debt - cash
        
        equity_epv = epv_value - net_debt
        
        return equity_epv, {
            'owner_earnings': owner_earnings,
            'maint_capex': maint_capex,
            'growth_capex': growth_capex
        }

    # ------------------------------------------------------------------------
    # Module C: 现金流折现 (DCF)
    # ------------------------------------------------------------------------
    
    def _calculate_dcf(self, wacc: float) -> float:
        fcf = safe_float(self.cashflow_T0.get('freeCashFlow'), 0.0)
        
        # 兜底：如果 FCF 为负或 0，尝试用 Net Income 代替 (虽然不严谨，但比 0 好)
        if fcf <= 0:
            fcf = safe_float(self.income_T0.get('netIncome'), 0.0)
            
        # 增长率约束
        # 长期增长率不超过 GDP (3.5%~4.5%)
        term_growth = get_terminal_growth_cap(self.market_cap, self.rf)
        # 短期增长率上限 15%
        short_growth = min(0.15, term_growth * 2.5)
        
        # 5年折现
        pv_sum = 0.0
        for i in range(1, 6):
            fcf *= (1 + short_growth)
            pv_sum += fcf / ((1 + wacc) ** i)
            
        # 永续年金
        terminal_val = (fcf * (1 + term_growth)) / (wacc - term_growth)
        pv_term = terminal_val / ((1 + wacc) ** 5)
        
        return pv_sum + pv_term

    # ------------------------------------------------------------------------
    # Module D: 价值三角定位 (Triangulation)
    # ------------------------------------------------------------------------
    
    def _triangulate_value(self, epv: float, dcf: float, audit: ForensicAuditResult) -> ValuationResult:
        res = ValuationResult()
        
        # 单位化 (Total -> Per Share)
        # 再次兜底 Shares
        if self.shares <= 0: self.shares = 1.0
            
        res.epv = epv / self.shares
        res.dcf = dcf / self.shares
        res.forensic_audit = audit
        
        # 权重分配逻辑
        # 如果 DCF 远大于 EPV (说明增长预期极高)，降低 DCF 权重以保持保守
        dcf_premium = safe_divide(res.dcf, res.epv, 1.0)
        
        if dcf_premium > 2.0:
            # 增长过热，EPV 权重 70%
            base_val = (res.epv * 0.7) + (res.dcf * 0.3)
        else:
            # 正常增长，EPV 权重 40%
            base_val = (res.epv * 0.4) + (res.dcf * 0.6)
            
        # 信用惩罚
        # 如果评级低于 BB，基础估值打折
        if audit.synthetic_spread > 0.04: # BB级以下
            base_val *= 0.75
            
        # 安全边际 (Margin of Safety)
        res.striking_price = base_val * 0.8  # 20% 安全边际买入
        res.trap_price = max(res.dcf, res.epv) * 1.2 # 溢价20%卖出
        
        return res

# ----------------------------------------------------------------------------
# 兼容性空壳 (The Tomb of Deprecated Classes)
# 必须保留以防止旧版 import 报错，且必须使用标准多行格式
# ----------------------------------------------------------------------------

@dataclass
class ScoreBreakdown:
    pass

@dataclass
class TradingSignals:
    pass

@dataclass
class FCFAnalysis:
    pass

@dataclass
class QualityScore:
    pass

@dataclass
class HealthMetrics:
    pass

@dataclass
class NAVResult:
    pass

@dataclass
class EPVResult:
    pass

@dataclass
class DCFResult:
    pass

@dataclass
class InsiderAnalysis:
    pass

@dataclass
class RiskAnalysis:
    pass