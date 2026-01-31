"""
RationalInvest AI Client - v4.6 Stable
======================================
1. 修复 ImportError 问题
2. 支持动态模型切换
3. 增强错误处理
"""

import logging
import requests
from typing import Dict
from dataclasses import dataclass

logger = logging.getLogger(__name__)

CLAUDE_API_URL = "https://api.anthropic.com/v1/messages"

@dataclass
class AIReport:
    summary: str = "数据解析中..."
    analysis: str = "等待审计..."
    decision: str = "计算中..."
    risks: str = "扫描中..."
    action: str = "待定..."
    success: bool = False
    error: str = None
    
    def to_text(self) -> str:
        if not self.success:
            return f"AI 报告生成失败: {self.error or '未知错误'}"
        
        return f"""
╔══════════════════════════════════════════════════╗
║          AI 投资决策报告 (统帅发令)               ║
╚══════════════════════════════════════════════════╝

📊 【审计概要】
{self.summary}

🔍 【价值分析】
{self.analysis}

💡 【投资决策】
{self.decision}

⚠️ 【风险评估】
{self.risks}

🎯 【行动建议】
{self.action}
""".strip()

@dataclass
class PortfolioReport:
    macro_assessment: str = ""
    allocation: str = ""
    action_plan: str = ""
    risks: str = ""
    success: bool = False
    error: str = None
    
    def to_text(self) -> str:
        if not self.success:
            return f"策略生成失败: {self.error}"
        return f"【宏观】\n{self.macro_assessment}\n\n【配置】\n{self.allocation}\n\n【行动】\n{self.action_plan}\n\n【风险】\n{self.risks}"

class ClaudeClient:
    
    def __init__(self, api_key: str = None, model: str = "claude-3-5-sonnet-20240620"):
        self._api_key = api_key
        # 如果传入的模型名为空，使用默认值
        self._model = model.strip() if model and model.strip() else "claude-3-5-sonnet-20240620"
        self._session = requests.Session()
    
    def _call_api(self, prompt: str, max_tokens: int = 3000) -> str:
        if not self._api_key:
            raise ValueError("Claude API Key 未配置")
        
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        
        request_data = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}]
        }
        
        try:
            # 增加超时时间到 120秒
            resp = self._session.post(CLAUDE_API_URL, json=request_data, headers=headers, timeout=120)
            
            if resp.status_code != 200:
                error_body = resp.json().get('error', {})
                error_msg = error_body.get('message', 'Unknown error')
                
                if resp.status_code == 404:
                    raise ValueError(f"模型 '{self._model}' 不存在或无权访问。请在设置中更换模型ID。")
                elif resp.status_code == 401:
                    raise ValueError("API Key 无效，请检查设置。")
                elif resp.status_code == 429:
                    raise ValueError("触发速率限制 (429)，请稍后重试。")
                else:
                    raise ValueError(f"API Error {resp.status_code}: {error_msg}")
            
            content = resp.json().get('content', [{}])[0].get('text', '')
            if not content: raise ValueError("API 返回空内容")
            return content
            
        except Exception as e:
            logger.error(f"Claude API 调用失败: {e}")
            raise

    def generate_report(self, symbol: str, payload: Dict) -> AIReport:
        try:
            prompt = self._build_stock_prompt(symbol, payload)
            content = self._call_api(prompt)
            return self._parse_stock_response(content)
        except Exception as e:
            return AIReport(success=False, error=str(e))

    def generate_portfolio_strategy(self, payload: Dict) -> PortfolioReport:
        try:
            prompt = self._build_portfolio_prompt(payload)
            content = self._call_api(prompt, max_tokens=4000)
            return self._parse_portfolio_response(content)
        except Exception as e:
            return PortfolioReport(success=False, error=str(e))

    def _build_stock_prompt(self, symbol: str, payload: Dict) -> str:
        vm = payload.get('valuation_menu', {})
        pa = payload.get('price_anchors', {})
        fa = payload.get('forensic_audit', {})
        macro = payload.get('macro_alignment', {})
        
        price = vm.get('current_price_display', 'N/A')
        epv = vm.get('epv_ps_display', 'N/A')
        dcf = vm.get('dcf_ps_display', 'N/A')
        
        wacc = fa.get('wacc', 0.0)
        roic = fa.get('roic', 0.0)
        spread = roic - wacc
        z_score = fa.get('z_score', 0.0)
        m_score = fa.get('m_score', 0.0)
        rating = fa.get('synthetic_rating', 'N/A')
        
        return f"""
你是一位基于 RationalInvest 算法的首席法证审计师。
【标的: {symbol}】
1. **宏观**: 10Y美债 {macro.get('treasury_10y_display', 'N/A')}
2. **效率**: ROIC {roic:.1%} vs WACC {wacc:.1%} (Spread: {spread:.1%})
3. **体检**: 评级 {rating} | Z-Score {z_score:.2f} | M-Score {m_score:.2f}
4. **估值**: Price {price} | EPV {epv} | DCF {dcf} | Striking {pa.get('striking_price_display')} | Trap {pa.get('trap_price_display')}

请严格按照以下 5 个标题输出机构级报告，不要任何开场白：
【审计概要】
【价值分析】
【投资决策】
【风险评估】
【行动建议】
"""

    def _parse_stock_response(self, content: str) -> AIReport:
        report = AIReport(success=True)
        lines = content.strip().split('\n')
        current_section = None
        buffer = {'审计概要': [], '价值分析': [], '投资决策': [], '风险评估': [], '行动建议': []}
        
        for line in lines:
            line = line.strip()
            if not line: continue
            if '【审计概要】' in line: current_section = '审计概要'; continue
            if '【价值分析】' in line: current_section = '价值分析'; continue
            if '【投资决策】' in line: current_section = '投资决策'; continue
            if '【风险评估】' in line: current_section = '风险评估'; continue
            if '【行动建议】' in line: current_section = '行动建议'; continue
            if current_section: buffer[current_section].append(line)
        
        report.summary = '\n'.join(buffer['审计概要']) or "AI 未返回"
        report.analysis = '\n'.join(buffer['价值分析']) or "AI 未返回"
        report.decision = '\n'.join(buffer['投资决策']) or "AI 未返回"
        report.risks = '\n'.join(buffer['风险评估']) or "AI 未返回"
        report.action = '\n'.join(buffer['行动建议']) or "AI 未返回"
        return report

    def _build_portfolio_prompt(self, payload: Dict) -> str:
        return f"""
        基于以下组合数据生成策略：
        宏观: {payload.get('macro_context', {})}
        持仓: {len(payload.get('watchlist_audits', []))} 个
        请按以下格式输出：
        【宏观环境评估】...
        【资产配置建议】...
        【行动计划】...
        【风险提示】...
        """

    def _parse_portfolio_response(self, content: str) -> PortfolioReport:
        report = PortfolioReport(success=True)
        buffer = {'宏观环境评估': [], '资产配置建议': [], '行动计划': [], '风险提示': []}
        current = None
        for line in content.split('\n'):
            line = line.strip()
            if '【宏观环境评估】' in line: current = '宏观环境评估'; continue
            if '【资产配置建议】' in line: current = '资产配置建议'; continue
            if '【行动计划】' in line: current = '行动计划'; continue
            if '【风险提示】' in line: current = '风险提示'; continue
            if current: buffer[current].append(line)
        
        report.macro_assessment = '\n'.join(buffer['宏观环境评估'])
        report.allocation = '\n'.join(buffer['资产配置建议'])
        report.action_plan = '\n'.join(buffer['行动计划'])
        report.risks = '\n'.join(buffer['风险提示'])
        return report