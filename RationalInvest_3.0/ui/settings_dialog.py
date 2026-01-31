"""
RationalInvest 设置对话框
========================
API Key 管理和应用设置

功能:
- API Key 输入与保存
- 一键连接测试
- 友好的错误提示
- 应用偏好设置
"""

import logging
from typing import Optional, Dict
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGridLayout,
    QLabel, QLineEdit, QPushButton, QGroupBox, QTabWidget,
    QWidget, QTextEdit, QSpacerItem, QSizePolicy, QMessageBox,
    QFrame, QProgressBar
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QIcon

from .theme import Colors, Fonts, Spacing, STYLESHEET
from .api_manager import (
    get_api_manager, APIManager, APITestResult, APIErrorCode,
    APITestWorker
)

logger = logging.getLogger(__name__)


# ============================================================================
# API Key 输入组件
# ============================================================================

class APIKeyInput(QWidget):
    """
    单个 API Key 输入组件
    
    包含:
    - 密码输入框
    - 显示/隐藏切换
    - 测试连接按钮
    - 状态指示器
    """
    
    # 信号
    keyChanged = pyqtSignal(str, str)  # service, key
    testRequested = pyqtSignal(str)    # service
    
    def __init__(self, service: str, info: dict, parent=None):
        super().__init__(parent)
        
        self.service = service
        self.info = info
        self._is_testing = False
        
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, Spacing.MEDIUM)
        layout.setSpacing(Spacing.SMALL)
        
        # 标题行
        title_layout = QHBoxLayout()
        
        # 服务名称
        name_label = QLabel(self.info.get('name', self.service))
        name_label.setObjectName("headerLabel")
        name_label.setFont(QFont(Fonts.FAMILY_PRIMARY, Fonts.SIZE_SUBHEADER, QFont.Weight.Bold))
        title_layout.addWidget(name_label)
        
        # 必需/可选标记
        if self.info.get('required'):
            required_label = QLabel("(必需)")
            required_label.setStyleSheet(f"color: {Colors.RED}; font-size: 11px;")
        else:
            required_label = QLabel("(可选)")
            required_label.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 11px;")
        title_layout.addWidget(required_label)
        
        title_layout.addStretch()
        
        # 状态指示
        self.status_label = QLabel("● 未配置")
        self.status_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        title_layout.addWidget(self.status_label)
        
        layout.addLayout(title_layout)
        
        # 描述
        desc_label = QLabel(self.info.get('description', ''))
        desc_label.setObjectName("mutedLabel")
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(desc_label)
        
        # 输入行
        input_layout = QHBoxLayout()
        input_layout.setSpacing(Spacing.SMALL)
        
        # Key 输入框
        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setPlaceholderText(self.info.get('placeholder', '输入 API Key...'))
        self.key_input.setMinimumHeight(40)
        self.key_input.textChanged.connect(self._on_text_changed)
        input_layout.addWidget(self.key_input, stretch=1)
        
        # 显示/隐藏按钮
        self.toggle_btn = QPushButton("👁")
        self.toggle_btn.setFixedSize(40, 40)
        self.toggle_btn.setToolTip("显示/隐藏")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.toggled.connect(self._toggle_visibility)
        input_layout.addWidget(self.toggle_btn)
        
        # 测试按钮
        self.test_btn = QPushButton("测试连接")
        self.test_btn.setFixedWidth(90)
        self.test_btn.setMinimumHeight(40)
        self.test_btn.clicked.connect(self._on_test_clicked)
        input_layout.addWidget(self.test_btn)
        
        layout.addLayout(input_layout)
        
        # 测试结果区域
        self.result_frame = QFrame()
        self.result_frame.setObjectName("card")
        self.result_frame.setVisible(False)
        
        result_layout = QVBoxLayout(self.result_frame)
        result_layout.setContentsMargins(Spacing.MEDIUM, Spacing.SMALL, Spacing.MEDIUM, Spacing.SMALL)
        
        self.result_title = QLabel()
        self.result_title.setFont(QFont(Fonts.FAMILY_PRIMARY, Fonts.SIZE_BODY, QFont.Weight.Bold))
        result_layout.addWidget(self.result_title)
        
        self.result_detail = QLabel()
        self.result_detail.setWordWrap(True)
        self.result_detail.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        result_layout.addWidget(self.result_detail)
        
        self.result_time = QLabel()
        self.result_time.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 10px;")
        result_layout.addWidget(self.result_time)
        
        layout.addWidget(self.result_frame)
        
        # 获取 Key 链接
        url = self.info.get('url', '')
        if url:
            link_label = QLabel(f'<a href="{url}" style="color: {Colors.TEXT_LINK};">获取 API Key →</a>')
            link_label.setOpenExternalLinks(True)
            link_label.setStyleSheet(f"font-size: 11px;")
            layout.addWidget(link_label)
    
    def _toggle_visibility(self, checked: bool):
        """切换密码可见性"""
        if checked:
            self.key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.toggle_btn.setText("🙈")
        else:
            self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.toggle_btn.setText("👁")
    
    def _on_text_changed(self, text: str):
        """文本变化时"""
        self.keyChanged.emit(self.service, text)
        self.result_frame.setVisible(False)
    
    def _on_test_clicked(self):
        """点击测试按钮"""
        if self._is_testing:
            return
        
        key = self.key_input.text().strip()
        if not key:
            QMessageBox.warning(self, "提示", "请先输入 API Key")
            return
        
        self.testRequested.emit(self.service)
    
    def set_key(self, key: str):
        """设置 Key 值"""
        self.key_input.setText(key or '')
        self._update_status(bool(key))
    
    def get_key(self) -> str:
        """获取 Key 值"""
        return self.key_input.text().strip()
    
    def _update_status(self, configured: bool):
        """更新状态显示"""
        if configured:
            self.status_label.setText("● 已配置")
            self.status_label.setStyleSheet(f"color: {Colors.GREEN};")
        else:
            self.status_label.setText("● 未配置")
            self.status_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
    
    def set_testing(self, testing: bool):
        """设置测试中状态"""
        self._is_testing = testing
        self.test_btn.setEnabled(not testing)
        self.key_input.setEnabled(not testing)
        
        if testing:
            self.test_btn.setText("测试中...")
            self.result_frame.setVisible(False)
        else:
            self.test_btn.setText("测试连接")
    
    def show_result(self, result: APITestResult):
        """显示测试结果"""
        self.set_testing(False)
        self.result_frame.setVisible(True)
        
        # 设置标题颜色
        if result.success:
            self.result_title.setStyleSheet(f"color: {Colors.GREEN};")
            self._update_status(True)
        else:
            self.result_title.setStyleSheet(f"color: {Colors.RED};")
        
        self.result_title.setText(result.message)
        self.result_detail.setText(result.details)
        
        if result.response_time_ms:
            self.result_time.setText(f"响应时间: {result.response_time_ms:.0f}ms")
            self.result_time.setVisible(True)
        else:
            self.result_time.setVisible(False)


# ============================================================================
# API 设置页面
# ============================================================================

class APISettingsPage(QWidget):
    """API 设置页面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.api_manager = get_api_manager()
        self.key_inputs: Dict[str, APIKeyInput] = {}
        self._test_workers: Dict[str, APITestWorker] = {}
        
        self._setup_ui()
        self._load_keys()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LARGE, Spacing.LARGE, Spacing.LARGE, Spacing.LARGE)
        layout.setSpacing(Spacing.LARGE)
        
        # 标题
        title = QLabel("API 密钥配置")
        title.setObjectName("headerLabel")
        title.setFont(QFont(Fonts.FAMILY_PRIMARY, Fonts.SIZE_HEADER, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # 说明
        desc = QLabel(
            "配置以下 API 密钥以启用相应功能。密钥将加密存储在本地，不会上传到任何服务器。"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(desc)
        
        # 分隔线
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet(f"background-color: {Colors.BORDER_DEFAULT};")
        layout.addWidget(separator)
        
        # API Key 输入组件
        for service in self.api_manager.get_all_services():
            info = self.api_manager.get_service_info(service)
            
            key_input = APIKeyInput(service, info, self)
            key_input.testRequested.connect(self._on_test_requested)
            
            self.key_inputs[service] = key_input
            layout.addWidget(key_input)
        
        # 弹性空间
        layout.addStretch()
        
        # 底部按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(Spacing.MEDIUM)
        
        # 全部测试按钮
        self.test_all_btn = QPushButton("测试所有连接")
        self.test_all_btn.setMinimumHeight(40)
        self.test_all_btn.clicked.connect(self._test_all_connections)
        button_layout.addWidget(self.test_all_btn)
        
        button_layout.addStretch()
        
        # 保存按钮
        self.save_btn = QPushButton("保存配置")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.setMinimumWidth(120)
        self.save_btn.clicked.connect(self._save_keys)
        button_layout.addWidget(self.save_btn)
        
        layout.addLayout(button_layout)
    
    def _load_keys(self):
        """加载已保存的 Keys"""
        for service, key_input in self.key_inputs.items():
            key = self.api_manager.get_key(service)
            key_input.set_key(key)
    
    def _save_keys(self):
        """保存所有 Keys"""
        success_count = 0
        fail_count = 0
        
        for service, key_input in self.key_inputs.items():
            key = key_input.get_key()
            
            if key:
                if self.api_manager.save_key(service, key):
                    success_count += 1
                else:
                    fail_count += 1
            else:
                # 如果输入为空，删除已存储的 Key
                self.api_manager.delete_key(service)
        
        if fail_count == 0:
            QMessageBox.information(self, "保存成功", f"已保存 {success_count} 个 API Key")
        else:
            QMessageBox.warning(self, "部分保存失败", f"成功: {success_count}, 失败: {fail_count}")
    
    def _on_test_requested(self, service: str):
        """处理测试请求"""
        key_input = self.key_inputs.get(service)
        if not key_input:
            return
        
        key = key_input.get_key()
        if not key:
            return
        
        key_input.set_testing(True)
        
        # 创建测试 Worker
        worker = APITestWorker(service, key)
        worker.signals.finished.connect(self._on_test_finished)
        self._test_workers[service] = worker
        worker.start()
    
    def _on_test_finished(self, service: str, result: APITestResult):
        """测试完成回调"""
        key_input = self.key_inputs.get(service)
        if key_input:
            key_input.show_result(result)
        
        # 清理 Worker
        if service in self._test_workers:
            del self._test_workers[service]
    
    def _test_all_connections(self):
        """测试所有已配置的连接"""
        tested = 0
        for service, key_input in self.key_inputs.items():
            key = key_input.get_key()
            if key:
                self._on_test_requested(service)
                tested += 1
        
        if tested == 0:
            QMessageBox.information(self, "提示", "没有已配置的 API Key")


# ============================================================================
# 通用设置页面
# ============================================================================

class GeneralSettingsPage(QWidget):
    """通用设置页面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.LARGE, Spacing.LARGE, Spacing.LARGE, Spacing.LARGE)
        layout.setSpacing(Spacing.LARGE)
        
        # 标题
        title = QLabel("通用设置")
        title.setObjectName("headerLabel")
        title.setFont(QFont(Fonts.FAMILY_PRIMARY, Fonts.SIZE_HEADER, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # 数据设置组
        data_group = QGroupBox("数据设置")
        data_layout = QFormLayout(data_group)
        
        # 缓存有效期
        cache_label = QLabel("报价缓存: 1 小时 | 财报缓存: 30 天")
        cache_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        data_layout.addRow("缓存策略:", cache_label)
        
        layout.addWidget(data_group)
        
        # 显示设置组
        display_group = QGroupBox("显示设置")
        display_layout = QFormLayout(display_group)
        
        currency_label = QLabel("USD ($)")
        display_layout.addRow("货币单位:", currency_label)
        
        number_label = QLabel("千分位分隔符 (1,234,567.89)")
        display_layout.addRow("数字格式:", number_label)
        
        layout.addWidget(display_group)
        
        # 关于信息
        about_group = QGroupBox("关于")
        about_layout = QVBoxLayout(about_group)
        
        from config import ALGORITHM_VERSION
        
        about_text = f"""
        <p><b>RationalInvest</b></p>
        <p>基于 Graham-Greenwald 价值投资框架的量化分析终端</p>
        <p>算法版本: {ALGORITHM_VERSION}</p>
        <p>技术栈: Python + PyQt6 + SQLite + matplotlib</p>
        <br>
        <p style="color: {Colors.TEXT_MUTED};">
        本软件仅供投资研究参考，不构成任何投资建议。
        </p>
        """
        
        about_label = QLabel(about_text)
        about_label.setWordWrap(True)
        about_layout.addWidget(about_label)
        
        layout.addWidget(about_group)
        
        layout.addStretch()


# ============================================================================
# 设置对话框
# ============================================================================

class SettingsDialog(QDialog):
    """
    设置对话框
    
    包含多个设置标签页
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setWindowTitle("设置")
        self.setMinimumSize(650, 700)
        self.setModal(True)
        
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 标签页
        self.tab_widget = QTabWidget()
        
        # API 设置页
        self.api_page = APISettingsPage()
        self.tab_widget.addTab(self.api_page, "API 密钥")
        
        # 通用设置页
        self.general_page = GeneralSettingsPage()
        self.tab_widget.addTab(self.general_page, "通用设置")
        
        layout.addWidget(self.tab_widget)
        
        # 底部按钮
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(Spacing.LARGE, Spacing.MEDIUM, Spacing.LARGE, Spacing.LARGE)
        button_layout.addStretch()
        
        close_btn = QPushButton("关闭")
        close_btn.setMinimumWidth(100)
        close_btn.setMinimumHeight(36)
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)


# ============================================================================
# 快速 API 配置向导
# ============================================================================

class QuickSetupWizard(QDialog):
    """
    快速配置向导
    
    首次启动时引导用户配置必需的 API Key
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setWindowTitle("欢迎使用 RationalInvest")
        self.setFixedSize(550, 500)
        self.setModal(True)
        
        self.api_manager = get_api_manager()
        self._test_worker = None
        
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(Spacing.XLARGE, Spacing.XLARGE, Spacing.XLARGE, Spacing.XLARGE)
        layout.setSpacing(Spacing.LARGE)
        
        # 标题
        title = QLabel("🚀 快速开始")
        title.setFont(QFont(Fonts.FAMILY_PRIMARY, Fonts.SIZE_TITLE, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # 说明
        desc = QLabel(
            "欢迎使用 RationalInvest！\n\n"
            "要开始使用，您需要配置 FMP (Financial Modeling Prep) API Key。\n"
            "这是获取财务数据的必需配置。"
        )
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(desc)
        
        # FMP Key 输入
        fmp_group = QGroupBox("FMP API Key")
        fmp_layout = QVBoxLayout(fmp_group)
        
        fmp_desc = QLabel("用于获取 5 年财报、实时股价、内幕交易等核心数据")
        fmp_desc.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 11px;")
        fmp_layout.addWidget(fmp_desc)
        
        input_layout = QHBoxLayout()
        
        self.fmp_input = QLineEdit()
        self.fmp_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.fmp_input.setPlaceholderText("输入 FMP API Key...")
        self.fmp_input.setMinimumHeight(44)
        input_layout.addWidget(self.fmp_input)
        
        self.test_btn = QPushButton("测试")
        self.test_btn.setMinimumHeight(44)
        self.test_btn.setMinimumWidth(80)
        self.test_btn.clicked.connect(self._test_connection)
        input_layout.addWidget(self.test_btn)
        
        fmp_layout.addLayout(input_layout)
        
        # 获取链接
        link = QLabel(
            f'<a href="https://financialmodelingprep.com/developer" '
            f'style="color: {Colors.TEXT_LINK};">免费注册获取 API Key →</a>'
        )
        link.setOpenExternalLinks(True)
        fmp_layout.addWidget(link)
        
        # 测试结果
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        self.result_label.setVisible(False)
        fmp_layout.addWidget(self.result_label)
        
        layout.addWidget(fmp_group)
        
        layout.addStretch()
        
        # 底部按钮
        button_layout = QHBoxLayout()
        
        skip_btn = QPushButton("稍后配置")
        skip_btn.clicked.connect(self.reject)
        button_layout.addWidget(skip_btn)
        
        button_layout.addStretch()
        
        self.save_btn = QPushButton("保存并开始")
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.setMinimumWidth(120)
        self.save_btn.clicked.connect(self._save_and_start)
        button_layout.addWidget(self.save_btn)
        
        layout.addLayout(button_layout)
    
    def _test_connection(self):
        """测试 FMP 连接"""
        key = self.fmp_input.text().strip()
        if not key:
            QMessageBox.warning(self, "提示", "请输入 API Key")
            return
        
        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中...")
        self.result_label.setVisible(False)
        
        self._test_worker = APITestWorker('FMP', key)
        self._test_worker.signals.finished.connect(self._on_test_finished)
        self._test_worker.start()
    
    def _on_test_finished(self, service: str, result: APITestResult):
        """测试完成"""
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试")
        
        self.result_label.setVisible(True)
        
        if result.success:
            self.result_label.setStyleSheet(f"color: {Colors.GREEN};")
            self.result_label.setText(f"✓ {result.message}")
        else:
            self.result_label.setStyleSheet(f"color: {Colors.RED};")
            self.result_label.setText(f"✗ {result.message}\n{result.details}")
    
    def _save_and_start(self):
        """保存并开始"""
        key = self.fmp_input.text().strip()
        
        if not key:
            QMessageBox.warning(self, "提示", "请输入 FMP API Key")
            return
        
        if self.api_manager.save_key('FMP', key):
            self.accept()
        else:
            QMessageBox.critical(self, "错误", "保存 API Key 失败")
    
    @staticmethod
    def should_show() -> bool:
        """检查是否应该显示向导"""
        manager = get_api_manager()
        return not manager.key_exists('FMP')


# ============================================================================
# 测试入口
# ============================================================================

if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    
    # 测试快速向导
    if QuickSetupWizard.should_show():
        wizard = QuickSetupWizard()
        wizard.exec()
    
    # 测试设置对话框
    dialog = SettingsDialog()
    dialog.exec()
    
    sys.exit(0)
