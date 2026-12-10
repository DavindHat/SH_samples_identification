"""Тёмная тема приложения (QSS) и палитра."""
from __future__ import annotations

# Базовые цвета палитры (используются также в коде виджетов)
BG = "#1e1f22"
BG_ALT = "#26282d"
BASE = "#2b2e34"
SURFACE = "#31353c"
BORDER = "#3c414a"
TEXT = "#e6e8ec"
TEXT_DIM = "#9aa1ad"
ACCENT = "#4f8ccf"
ACCENT_HOVER = "#67a1e0"
OK = "#57a86a"
WARN = "#d8b455"
ERR = "#e06c5a"

DARK_QSS = f"""
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Segoe UI", sans-serif;
    font-size: 10pt;
}}
QMainWindow, QDialog {{ background-color: {BG}; }}

QMenuBar {{ background-color: {BG_ALT}; border-bottom: 1px solid {BORDER}; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
QMenuBar::item:selected {{ background: {SURFACE}; border-radius: 4px; }}
QMenu {{ background-color: {BG_ALT}; border: 1px solid {BORDER}; }}
QMenu::item {{ padding: 5px 24px; }}
QMenu::item:selected {{ background-color: {ACCENT}; color: white; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}

QStatusBar {{ background-color: {BG_ALT}; border-top: 1px solid {BORDER}; }}
QStatusBar::item {{ border: none; }}

QTabWidget::pane {{ border: 1px solid {BORDER}; background: {BG}; top: -1px; }}
QTabBar::tab {{
    background: {BG_ALT}; color: {TEXT_DIM};
    padding: 7px 16px; border: 1px solid {BORDER}; border-bottom: none;
    border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px;
}}
QTabBar::tab:selected {{ background: {SURFACE}; color: {TEXT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}

QPushButton {{
    background-color: {SURFACE}; border: 1px solid {BORDER};
    border-radius: 5px; padding: 6px 14px; color: {TEXT};
}}
QPushButton:hover {{ background-color: {BORDER}; }}
QPushButton:pressed {{ background-color: {BASE}; }}
QPushButton:disabled {{ color: {TEXT_DIM}; background: {BASE}; }}
QPushButton#primary {{ background-color: {ACCENT}; border: none; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background-color: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background-color: {BASE}; color: {TEXT_DIM}; }}

QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 4px; padding: 4px 8px; }}
QToolButton:hover {{ background: {SURFACE}; border-color: {BORDER}; }}
QToolButton:checked {{ background: {ACCENT}; color: white; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background-color: {BASE}; border: 1px solid {BORDER};
    border-radius: 4px; padding: 4px 6px; selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
QPlainTextEdit:focus, QTextEdit:focus {{ border: 1px solid {ACCENT}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{ width: 16px; background: {SURFACE}; }}

QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {BG_ALT}; border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
}}

QCheckBox, QRadioButton {{ spacing: 7px; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER};
    border-radius: 3px; background: {BASE};
}}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {ACCENT}; border-color: {ACCENT};
}}

QGroupBox {{
    border: 1px solid {BORDER}; border-radius: 6px;
    margin-top: 12px; padding-top: 6px; font-weight: 600;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {TEXT_DIM}; }}

QTableView, QTreeView, QListView, QListView {{
    background-color: {BG}; alternate-background-color: {BG_ALT};
    gridline-color: {BORDER}; border: 1px solid {BORDER};
    selection-background-color: {ACCENT}; selection-color: white;
}}
QHeaderView::section {{
    background-color: {BG_ALT}; color: {TEXT_DIM};
    border: none; border-right: 1px solid {BORDER}; border-bottom: 1px solid {BORDER};
    padding: 5px 8px; font-weight: 600;
}}
QTableView QTableCornerSection::header {{ background: {BG_ALT}; border: none; }}

QProgressBar {{
    border: 1px solid {BORDER}; border-radius: 5px;
    background: {BASE}; text-align: center; color: {TEXT}; height: 18px;
}}
QProgressBar::chunk {{ background-color: {ACCENT}; border-radius: 4px; }}

QScrollBar:vertical {{ background: {BG}; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; min-height: 24px; border-radius: 5px; }}
QScrollBar::handle:vertical:hover {{ background: #565d68; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: {BG}; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; min-width: 24px; border-radius: 5px; }}
QScrollBar::handle:horizontal:hover {{ background: #565d68; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

QSplitter::handle {{ background: {BORDER}; }}
QToolTip {{ background-color: {BG_ALT}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px; }}
QLabel[dim="true"] {{ color: {TEXT_DIM}; }}
"""


def apply_dark_theme(app) -> None:
    """Включает Fusion-стиль с тёмной палитрой и QSS поверх."""
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication, QStyleFactory

    app.setStyle(QStyleFactory.create("Fusion"))

    pal = QPalette()
    role = QPalette.ColorRole
    pal.setColor(role.Window, QColor(BG))
    pal.setColor(role.WindowText, QColor(TEXT))
    pal.setColor(role.Base, QColor(BASE))
    pal.setColor(role.AlternateBase, QColor(BG_ALT))
    pal.setColor(role.Text, QColor(TEXT))
    pal.setColor(role.Button, QColor(SURFACE))
    pal.setColor(role.ButtonText, QColor(TEXT))
    pal.setColor(role.BrightText, QColor("#ffffff"))
    pal.setColor(role.Highlight, QColor(ACCENT))
    pal.setColor(role.HighlightedText, QColor("#ffffff"))
    pal.setColor(role.ToolTipBase, QColor(BG_ALT))
    pal.setColor(role.ToolTipText, QColor(TEXT))
    pal.setColor(role.PlaceholderText, QColor(TEXT_DIM))

    grole = QPalette.ColorGroup.Disabled
    dim = QColor(TEXT_DIM)
    pal.setColor(grole, role.WindowText, dim)
    pal.setColor(grole, role.Text, dim)
    pal.setColor(grole, role.ButtonText, dim)
    pal.setColor(grole, role.Highlight, QColor(BORDER))

    app.setPalette(pal)
    app.setStyleSheet(DARK_QSS)
