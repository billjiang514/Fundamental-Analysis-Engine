"""
RationalInvest 主窗口 - v4.7 严格修复版
========================================
核心修复: 
1. 修正 _refresh_watchlist 方法命名不一致导致的启动崩溃
2. 确保模型选择器 (Model Selector) 数据流正确
"""

import logging
from typing import Dict
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QPushButton, QTextEdit, QLabel, QGroupBox,
    QProgressBar, QStatusBar, QMessageBox, QSplitter, QListWidget,
    QListWidgetItem, QTabWidget, QComboBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSettings
from PyQt6.QtGui import QFont

logger = logging.getLogger(__name__)

# --- Worker 线程 ---
class AIReportWorker(QThread):
    completed = pyqtSignal(str)
    error = pyqtSignal(str)
    
    def __init__(self, key, model, sym, payload):
        super().__init__()
        self.k, self.m, self.s, self.p = key, model, sym, payload
        
    def run(self):
        try:
            from utils.ai_client import ClaudeClient
            client = ClaudeClient(self.k, self.m)
            self.completed.emit(client.generate_report(self.s, self.p).to_text())
        except Exception as e:
            self.error.emit(str(e))

class PortfolioAIWorker(QThread):
    completed = pyqtSignal(str)
    error = pyqtSignal(str)
    
    def __init__(self, key, model, payload):
        super().__init__()
        self.k, self.m, self.p = key, model, payload
        
    def run(self):
        try:
            from utils.ai_client import ClaudeClient
            client = ClaudeClient(self.k, self.m)
            self.completed.emit(client.generate_portfolio_strategy(self.p).to_text())
        except Exception as e:
            self.error.emit(str(e))

# --- 主窗口 ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._worker = None
        self._current_payload = {}
        self.settings = QSettings("RationalInvest", "v4.7")
        
        self._setup_ui()
        self._load_saved_keys()
        self._setup_connections()
        self._refresh_watchlist()  # 这里的调用现在能找到正确定义的方法了
    
    def _setup_ui(self):
        self.setWindowTitle("RationalInvest v4.7 Stable")
        self.setMinimumSize(1500, 950)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        # --- 顶部 API 设置区 ---
        top = QWidget()
        top_layout = QHBoxLayout(top)
        
        api_box = QGroupBox("API & Model Config")
        api_grid = QGridLayout(api_box)
        
        # API Keys
        self.fmp_key = QLineEdit()
        self.fmp_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.fmp_key.setPlaceholderText("FMP Key")
        
        self.fred_key = QLineEdit()
        self.fred_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.fred_key.setPlaceholderText("FRED Key")
        
        self.claude_key = QLineEdit()
        self.claude_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_key.setPlaceholderText("Claude Key")
        
        api_grid.addWidget(QLabel("FMP:"), 0, 0)
        api_grid.addWidget(self.fmp_key, 0, 1)
        api_grid.addWidget(QLabel("FRED:"), 0, 2)
        api_grid.addWidget(self.fred_key, 0, 3)
        api_grid.addWidget(QLabel("Claude:"), 0, 4)
        api_grid.addWidget(self.claude_key, 0, 5)
        
        # ★ Model Selector
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True) 
        self.model_combo.setMinimumWidth(200)
        self.model_combo.addItems([
            "claude-3-5-sonnet-20240620",  # 推荐
            "claude-3-haiku-20240307",     # 备用
            "claude-3-sonnet-20240229",    # 旧版
            "claude-3-opus-20240229"       # 昂贵
        ])
        
        api_grid.addWidget(QLabel("Model:"), 0, 6)
        api_grid.addWidget(self.model_combo, 0, 7)
        
        self.btn_save = QPushButton("Save Config")
        api_grid.addWidget(self.btn_save, 0, 8)
        
        top_layout.addWidget(api_box)
        
        # --- 控制区 ---
        ctrl_box = QGroupBox("Audit Control")
        ctrl_h = QHBoxLayout(ctrl_box)
        
        self.inp_sym = QLineEdit()
        self.inp_sym.setMaximumWidth(80)
        self.inp_sym.setPlaceholderText("AAPL")
        
        self.btn_run = QPushButton("🔍 Audit")
        self.btn_add = QPushButton("➕ Add")
        self.btn_ai = QPushButton("🧠 AI Analysis")
        self.btn_ai.setEnabled(False)
        
        ctrl_h.addWidget(QLabel("Sym:"))
        ctrl_h.addWidget(self.inp_sym)
        ctrl_h.addWidget(self.btn_run)
        ctrl_h.addWidget(self.btn_add)
        ctrl_h.addWidget(self.btn_ai)
        
        top_layout.addWidget(ctrl_box)
        
        # --- 组合策略 ---
        port_box = QGroupBox("Portfolio")
        port_h = QHBoxLayout(port_box)
        self.btn_port = QPushButton("🎯 Strategy")
        port_h.addWidget(self.btn_port)
        top_layout.addWidget(port_box)
        
        main_layout.addWidget(top)
        
        self.prog = QProgressBar()
        self.prog.setVisible(False)
        main_layout.addWidget(self.prog)
        
        # --- 主面板分割 ---
        split = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧
        left = QWidget()
        l_lay = QVBoxLayout(left)
        self.lst_wl = QListWidget()
        l_lay.addWidget(QLabel("Watchlist"))
        l_lay.addWidget(self.lst_wl)
        
        wl_btns = QHBoxLayout()
        self.btn_rm = QPushButton("Remove")
        self.btn_clr = QPushButton("Clear")
        wl_btns.addWidget(self.btn_rm)
        wl_btns.addWidget(self.btn_clr)
        l_lay.addLayout(wl_btns)
        
        self.txt_macro = QTextEdit()
        self.txt_macro.setMaximumHeight(80)
        self.txt_macro.setReadOnly(True)
        l_lay.addWidget(QLabel("Macro"))
        l_lay.addWidget(self.txt_macro)
        
        self.txt_val = QTextEdit()
        self.txt_val.setReadOnly(True)
        l_lay.addWidget(QLabel("Valuation"))
        l_lay.addWidget(self.txt_val)
        split.addWidget(left)
        
        # 中间
        mid = QWidget()
        m_lay = QVBoxLayout(mid)
        tabs = QTabWidget()
        self.txt_ai = QTextEdit()
        self.txt_port = QTextEdit()
        tabs.addTab(self.txt_ai, "Stock Report")
        tabs.addTab(self.txt_port, "Portfolio Strategy")
        m_lay.addWidget(tabs)
        
        try:
            from ui.chart_widget import ChartWidget
            self.chart = ChartWidget()
            m_lay.addWidget(self.chart)
        except:
            self.chart = None
            m_lay.addWidget(QLabel("Chart Module Missing"))
        split.addWidget(mid)
        
        # 右侧
        right = QWidget()
        r_lay = QVBoxLayout(right)
        self.txt_anchor = QTextEdit()
        self.txt_anchor.setMaximumHeight(150)
        self.txt_anchor.setReadOnly(True)
        r_lay.addWidget(QLabel("Price Anchors"))
        r_lay.addWidget(self.txt_anchor)
        
        self.txt_audit = QTextEdit()
        self.txt_audit.setReadOnly(True)
        r_lay.addWidget(QLabel("Forensic Audit"))
        r_lay.addWidget(self.txt_audit)
        
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        r_lay.addWidget(QLabel("System Log"))
        r_lay.addWidget(self.txt_log)
        split.addWidget(right)
        
        split.setSizes([200, 600, 300])
        main_layout.addWidget(split)
        
    def _setup_connections(self):
        self.btn_save.clicked.connect(self._save_keys)
        self.btn_run.clicked.connect(self._run)
        self.btn_ai.clicked.connect(self._ai)
        self.btn_port.clicked.connect(self._port)
        self.btn_add.clicked.connect(self._add)
        self.btn_rm.clicked.connect(self._rm)
        self.btn_clr.clicked.connect(self._clr)
        self.inp_sym.returnPressed.connect(self._run)
        self.lst_wl.itemDoubleClicked.connect(lambda i: (self.inp_sym.setText(i.text()), self._run()))

    def _load_saved_keys(self):
        try:
            from storage.storage_manager import get_storage
            s = get_storage()
            self.fmp_key.setText(s.api_keys.get_key('FMP_API_KEY') or "")
            self.fred_key.setText(s.api_keys.get_key('FRED_API_KEY') or "")
            self.claude_key.setText(s.api_keys.get_key('ANTHROPIC_API_KEY') or "")
            
            saved_model = self.settings.value("claude_model", "claude-3-5-sonnet-20240620")
            self.model_combo.setCurrentText(saved_model)
        except: pass

    def _save_keys(self):
        try:
            from storage.storage_manager import get_storage
            s = get_storage()
            s.api_keys.save_key('FMP_API_KEY', self.fmp_key.text().strip())
            s.api_keys.save_key('FRED_API_KEY', self.fred_key.text().strip())
            s.api_keys.save_key('ANTHROPIC_API_KEY', self.claude_key.text().strip())
            
            self.settings.setValue("claude_model", self.model_combo.currentText().strip())
            
            QMessageBox.information(self, "Success", "Configuration Saved!")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _run(self):
        sym = self.inp_sym.text().strip().upper()
        if not sym: return
        self.btn_run.setEnabled(False)
        self.prog.setVisible(True)
        self.prog.setValue(0)
        self.txt_log.append(f"Analyzing {sym}...")
        
        try:
            from data.fmp_client import DataFetchWorker
            self._worker = DataFetchWorker(sym, self.fmp_key.text(), self.fred_key.text())
            self._worker.signals.log.connect(self.txt_log.append)
            self._worker.signals.completed.connect(self._done)
            self._worker.signals.error.connect(lambda e: (self.txt_log.append(e), self.btn_run.setEnabled(True)))
            self._worker.start()
        except Exception as e:
            self.txt_log.append(str(e))

    def _done(self, data, summary):
        self._current_payload = data.get('_ai_payload', {})
        sym = summary.get('symbol')
        
        try: 
            from storage.storage_manager import get_storage
            get_storage().save_audit(sym, data)
        except: pass
        
        p = self._current_payload
        vm = p.get('valuation_menu', {})
        pa = p.get('price_anchors', {})
        fa = p.get('forensic_audit', {})
        macro = p.get('macro_alignment', {})
        
        self.txt_macro.setPlainText(f"10Y: {macro.get('treasury_10y_display')}")
        self.txt_val.setPlainText(f"Price: {vm.get('current_price_display')}\nEPV: {vm.get('epv_ps_display')}\nDCF: {vm.get('dcf_ps_display')}")
        self.txt_anchor.setHtml(f"<b>Striking:</b> {pa.get('striking_price_display')}<br><b>Trap:</b> {pa.get('trap_price_display')}")
        self.txt_audit.setHtml(f"WACC: {fa.get('wacc',0)*100:.1f}%<br>Score: {fa.get('z_score',0):.2f}<br>Rating: {fa.get('synthetic_rating')}")
        
        if self.chart: 
            from config import is_index
            if not is_index(sym): self.chart.plot_blackstone_audit(sym, vm, pa, fa)
            
        self.btn_run.setEnabled(True)
        self.btn_ai.setEnabled(True)
        self.prog.setVisible(False)
        self._refresh_watchlist() # 修正：刷新关注列表

    def _ai(self):
        key = self.claude_key.text().strip()
        model = self.model_combo.currentText().strip()
        
        if not key: return QMessageBox.warning(self, "Tip", "Missing Claude Key")
        
        self.btn_ai.setEnabled(False)
        self.txt_ai.setPlainText(f"Calling {model}...")
        
        self._ai_worker = AIReportWorker(key, model, self.inp_sym.text(), self._current_payload)
        self._ai_worker.completed.connect(lambda t: (self.txt_ai.setPlainText(t), self.btn_ai.setEnabled(True)))
        self._ai_worker.error.connect(lambda e: (self.txt_ai.setPlainText(e), self.btn_ai.setEnabled(True)))
        self._ai_worker.start()

    def _port(self):
        try:
            from data.fmp_client import PortfolioAggregator
            key = self.claude_key.text().strip()
            model = self.model_combo.currentText().strip()
            
            agg = PortfolioAggregator.from_watchlist(self.fred_key.text())
            self._port_worker = PortfolioAIWorker(key, model, agg.generate())
            self._port_worker.completed.connect(self.txt_port.setPlainText)
            self._port_worker.start()
        except Exception as e:
            self.txt_log.append(str(e))

    def _add(self):
        s = self.inp_sym.text().upper()
        if s:
            from storage.storage_manager import get_storage
            get_storage().watchlist.add_symbol(s)
            self._refresh_watchlist() # 修正
            
    def _rm(self):
        i = self.lst_wl.currentItem()
        if i:
            from storage.storage_manager import get_storage
            get_storage().watchlist.remove_symbol(i.text())
            self._refresh_watchlist() # 修正
            
    def _clr(self):
        from storage.storage_manager import get_storage
        get_storage().watchlist.clear()
        self._refresh_watchlist() # 修正

    def _refresh_watchlist(self): # 修正：统一名称
        self.lst_wl.clear()
        try:
            from storage.storage_manager import get_storage
            for i in get_storage().watchlist.get_watchlist(): self.lst_wl.addItem(i['symbol'])
        except: pass