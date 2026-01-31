"""
RationalInvest 图表组件 - v3.5 华尔街机构版
================================================
核心升级:
1. 引入 "Forensic Pentagon" (法证五维雷达图) - 极度增强专业感
2. 修复中文乱码
3. 布局改为左右分栏：左侧估值三角，右侧法证雷达
"""

import logging
import numpy as np
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

try:
    import matplotlib
    matplotlib.use('QtAgg')
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    import matplotlib.pyplot as plt
    import matplotlib.gridspec as gridspec
    # 中文字体兜底
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'sans-serif']
    plt.rcParams['axes.unicode_minus'] = False 
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt

COLORS = {
    'bg': '#2d2d2d',
    'text': '#e0e0e0',
    'grid': '#444444',
    'epv': '#2196F3',
    'dcf': '#9C27B0',
    'price': '#CFD8DC',
    'striking': '#4CAF50',
    'trap': '#F44336',
    'radar_fill': '#00BCD4',
    'radar_line': '#00E5FF'
}

def safe_float(value: Any, default: float = 0.0) -> float:
    if value is None: return default
    try:
        if isinstance(value, str): value = value.replace('$', '').replace('%', '').replace(',', '')
        return float(value)
    except: return default

class ChartCanvas(FigureCanvas if MATPLOTLIB_AVAILABLE else QWidget):
    
    def __init__(self, parent=None, width: int = 10, height: int = 6, dpi: int = 100):
        if not MATPLOTLIB_AVAILABLE:
            super().__init__(parent)
            layout = QVBoxLayout(self)
            layout.addWidget(QLabel("Matplotlib Missing"))
            return
        
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.fig.set_facecolor(COLORS['bg'])
        super().__init__(self.fig)
        self.setParent(parent)
        
        plt.rcParams.update({
            'axes.facecolor': COLORS['bg'],
            'axes.edgecolor': COLORS['grid'],
            'axes.labelcolor': COLORS['text'],
            'text.color': COLORS['text'],
            'xtick.color': COLORS['text'],
            'ytick.color': COLORS['text'],
            'grid.color': COLORS['grid'],
            'grid.alpha': 0.3
        })

    def plot_blackstone_audit(self, symbol: str, vm: Dict, pa: Dict, fa: Dict):
        if not MATPLOTLIB_AVAILABLE: return
        self.fig.clear()
        
        # 1行2列：左边柱状图，右边雷达图
        gs = gridspec.GridSpec(1, 2, width_ratios=[1.2, 1])
        
        # === 左图：估值三角 (Valuation Triangulation) ===
        ax1 = self.fig.add_subplot(gs[0])
        
        price = safe_float(vm.get('current_price_display'))
        epv = safe_float(vm.get('epv_ps_display'))
        dcf = safe_float(vm.get('dcf_ps_display'))
        striking = safe_float(pa.get('striking_price'))
        
        labels = ['EPV\n(Floor)', 'Price\n(Market)', 'DCF\n(Ceiling)']
        values = [epv, price, dcf]
        
        bars = ax1.bar(labels, values, color=[COLORS['epv'], COLORS['price'], COLORS['dcf']], 
                      width=0.5, edgecolor='#666', linewidth=1, zorder=3)
        
        # 数值标签
        for bar, val in zip(bars, values):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height + (height*0.01),
                     f'${val:,.2f}', ha='center', va='bottom', color='white', fontweight='bold', fontsize=9)
        
        if striking > 0:
            ax1.axhline(y=striking, color=COLORS['striking'], linestyle='--', linewidth=1.5, label='Striking')
            ax1.text(len(labels)-0.6, striking, ' BUY ', color='white', 
                    bbox=dict(facecolor=COLORS['striking'], alpha=0.7, edgecolor='none', pad=1), fontsize=8)

        ax1.set_title(f'{symbol} Valuation Triangulation', fontsize=11, fontweight='bold', color='white', pad=15)
        ax1.grid(axis='y', zorder=0)
        ax1.spines['top'].set_visible(False)
        ax1.spines['right'].set_visible(False)
        
        # === 右图：法证五维雷达 (Forensic Pentagon) ===
        ax2 = self.fig.add_subplot(gs[1], polar=True)
        
        # 准备雷达数据 (归一化到 0-100)
        wacc = fa.get('wacc', 0.09)
        roic = fa.get('roic', 0.0)
        z_score = fa.get('z_score', 0.0)
        rating_score = self._rating_to_score(fa.get('synthetic_rating', 'N/A'))
        icr = fa.get('interest_coverage', 0.0)
        
        # 维度计算
        # 1. Capital Efficiency: ROIC vs WACC (如果 ROIC > 2*WACC 满分)
        score_efficency = min(100, max(0, (roic / max(wacc, 0.01)) * 50))
        # 2. Solvency: Z-Score (3.0 满分)
        score_solvency = min(100, max(0, (z_score / 3.0) * 100))
        # 3. Credit: Rating (AAA=100)
        score_credit = rating_score
        # 4. Safety: Interest Coverage (10x 满分)
        score_safety = min(100, max(0, (icr / 10.0) * 100))
        # 5. Value Gap: (EPV/Price) * 50. 如果 EPV > Price，分数高
        price_safe = max(price, 0.01)
        score_value = min(100, max(0, (epv / price_safe) * 80))

        stats = [score_efficency, score_solvency, score_credit, score_safety, score_value]
        labels_radar = ['Efficiency\n(ROIC)', 'Solvency\n(Z-Score)', 'Credit\n(Rating)', 'Safety\n(ICR)', 'Value\n(EPV)']
        
        # 闭合雷达图
        stats = np.concatenate((stats, [stats[0]]))
        angles = np.linspace(0, 2*np.pi, len(labels_radar), endpoint=False)
        angles = np.concatenate((angles, [angles[0]]))
        
        # 绘制
        ax2.plot(angles, stats, 'o-', linewidth=2, color=COLORS['radar_line'])
        ax2.fill(angles, stats, alpha=0.25, color=COLORS['radar_fill'])
        
        ax2.set_thetagrids(angles[:-1] * 180/np.pi, labels_radar, fontsize=9, color='#ccc')
        ax2.set_ylim(0, 100)
        ax2.grid(True, color=COLORS['grid'])
        ax2.set_facecolor(COLORS['bg'])
        
        # 去掉雷达图的极径标签 (0, 20, 40...)
        ax2.set_yticklabels([])
        
        ax2.set_title("Forensic Audit Profile", fontsize=11, fontweight='bold', color='white', pad=20)

        self.fig.tight_layout()
        self.draw()

    def _rating_to_score(self, rating: str) -> float:
        mapping = {'AAA': 100, 'AA': 90, 'A': 80, 'BBB': 70, 'BB': 50, 'B': 30, 'CCC': 10, 'D': 0}
        # 简单匹配前缀
        for k, v in mapping.items():
            if rating.startswith(k): return v
        return 50.0

    def plot_index(self, symbol: str, chart_data: Dict):
        # 保持不变
        pass

    def clear(self):
        if MATPLOTLIB_AVAILABLE:
            self.fig.clear()
            self.draw()

class ChartWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = ChartCanvas(self)
        layout.addWidget(self.canvas)
    
    def plot_blackstone_audit(self, symbol: str, vm: Dict, pa: Dict, fa: Dict):
        self.canvas.plot_blackstone_audit(symbol, vm, pa, fa)
        
    def plot_index(self, symbol: str, chart_data: Dict):
        self.canvas.plot_index(symbol, chart_data)
        
    def clear(self):
        self.canvas.clear()