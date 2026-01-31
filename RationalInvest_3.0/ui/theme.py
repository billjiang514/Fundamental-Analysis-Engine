"""
RationalInvest 主题样式 - v1.8
"""

STYLESHEET = """
QMainWindow {
    background-color: #1a1a2e;
}

QWidget {
    color: #eaeaea;
    font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
    font-size: 13px;
}

QLineEdit {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 4px;
    padding: 8px 12px;
    color: #eaeaea;
}

QLineEdit:focus {
    border-color: #e94560;
}

QPushButton {
    background-color: #e94560;
    color: white;
    border: none;
    border-radius: 4px;
    padding: 10px 20px;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #ff6b6b;
}

QPushButton:pressed {
    background-color: #c73e54;
}

QPushButton:disabled {
    background-color: #404040;
    color: #808080;
}

QTextEdit, QPlainTextEdit {
    background-color: #16213e;
    border: 1px solid #0f3460;
    border-radius: 4px;
    padding: 8px;
    color: #eaeaea;
}

QLabel {
    color: #eaeaea;
}

QGroupBox {
    border: 1px solid #0f3460;
    border-radius: 4px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: #e94560;
}

QProgressBar {
    border: 1px solid #0f3460;
    border-radius: 4px;
    text-align: center;
    background-color: #16213e;
}

QProgressBar::chunk {
    background-color: #e94560;
    border-radius: 3px;
}

QStatusBar {
    background-color: #0f3460;
    color: #eaeaea;
}

QMenuBar {
    background-color: #16213e;
}

QMenuBar::item:selected {
    background-color: #e94560;
}

QMenu {
    background-color: #16213e;
    border: 1px solid #0f3460;
}

QMenu::item:selected {
    background-color: #e94560;
}

QScrollBar:vertical {
    background-color: #16213e;
    width: 12px;
    border-radius: 6px;
}

QScrollBar::handle:vertical {
    background-color: #0f3460;
    border-radius: 6px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background-color: #e94560;
}
"""

COLORS = {
    'primary': '#e94560',
    'background': '#1a1a2e',
    'surface': '#16213e',
    'border': '#0f3460',
    'text': '#eaeaea',
    'success': '#4ade80',
    'warning': '#fbbf24',
    'error': '#ef4444',
}
