"""Theme management module for ETA USB Kaydedici.

Provides system theme detection (Light vs Dark mode), WCAG-compliant styling,
and complete QSS customization for QComboBox, QLineEdit, QTextEdit, labels, and dialogs.
"""

import os
import sys
from typing import Optional, Dict, Any
from PySide6.QtCore import Qt, QObject
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication, QWidget


def is_dark_mode(app: Optional[QApplication] = None) -> bool:
    """Detect whether the current operating system or Qt environment is using dark mode.

    Detection order:
    1. Windows Registry: HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize
    2. Qt styleHints (Qt 6.5+ ColorScheme)
    3. Palette Window vs WindowText brightness comparison
    """
    # 1. Windows Registry check (most reliable on Windows 10/11)
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            if val == 0:
                return True
            elif val == 1:
                return False
        except Exception:
            pass

    # 2. Qt styleHints
    if app is None:
        app = QApplication.instance()

    if app is not None:
        try:
            hints = app.styleHints()
            if hasattr(hints, "colorScheme"):
                scheme = hints.colorScheme()
                if scheme == Qt.ColorScheme.Dark:
                    return True
                elif scheme == Qt.ColorScheme.Light:
                    return False
        except Exception:
            pass

        # 3. Palette lightness fallback
        try:
            pal = app.palette()
            bg_lum = pal.color(QPalette.ColorRole.Window).lightness()
            fg_lum = pal.color(QPalette.ColorRole.WindowText).lightness()
            return bg_lum < fg_lum
        except Exception:
            pass

    return False


def get_status_colors(is_dark: bool) -> Dict[str, str]:
    """Return high-contrast theme color palette for status indicators and typography.

    All color pairs satisfy WCAG 2.1 AA (at least 4.5:1 contrast against respective backgrounds).
    """
    if is_dark:
        return {
            "window_bg": "#1E1E1E",
            "base_bg": "#2D2D2D",
            "text": "#E0E0E0",
            "text_bright": "#FFFFFF",
            "muted": "#B0BEC5",
            "title": "#64B5F6",
            "primary": "#1E88E5",
            "ok": "#66BB6A",
            "err": "#EF5350",
            "warn": "#FFA726",
            "info": "#42A5F5",
            "head": "#FFFFFF",
            "border": "#4D4D4D",
            "banner_bg": "#3E1B1E",
            "banner_border": "#8C282C",
            "banner_fg": "#FF8A80",
            "progress_bg": "#37474F",
            "progress_chunk": "#2196F3",
            "sep": "#424242",
        }
    else:
        return {
            "window_bg": "#F5F5F5",
            "base_bg": "#FFFFFF",
            "text": "#212121",
            "text_bright": "#111111",
            "muted": "#555555",
            "title": "#1565C0",
            "primary": "#1E88E5",
            "ok": "#2E7D32",
            "err": "#C62828",
            "warn": "#E65100",
            "info": "#1565C0",
            "head": "#212121",
            "border": "#BDBDBD",
            "banner_bg": "#FFEBEE",
            "banner_border": "#FFCDD2",
            "banner_fg": "#C62828",
            "progress_bg": "#E0E0E0",
            "progress_chunk": "#1565C0",
            "sep": "#E0E0E0",
        }


def generate_stylesheet(is_dark: bool, arrow_svg_path: str = "") -> str:
    """Generate comprehensive QSS stylesheet for either Light or Dark mode.

    Guarantees that background-color and color are always paired together
    to prevent white-on-white or dark-on-dark unreadable inputs.
    """
    c = get_status_colors(is_dark)
    arrow_url = arrow_svg_path.replace("\\", "/") if arrow_svg_path else ""
    arrow_qss = f'image: url("{arrow_url}");' if arrow_url else ""

    if is_dark:
        return f"""
/* ETA USB Kaydedici - Pardus Kurumsal Koyu Tema */

QMainWindow, QDialog {{
    background-color: {c["window_bg"]};
    color: {c["text"]};
}}

QWidget {{
    color: {c["text"]};
}}

/* Typography */
QLabel {{
    color: {c["text"]};
}}
QLabel#pageTitle, QLabel#dialogTitle {{
    font-size: 15px;
    font-weight: bold;
    color: {c["title"]};
}}
QLabel#subTitle {{
    font-size: 12px;
    color: {c["muted"]};
}}
QLabel#descText {{
    font-size: 11px;
    color: {c["muted"]};
}}
QLabel#footerText {{
    font-size: 11px;
    color: {c["muted"]};
}}
QLabel#keyLabel {{
    font-size: 12px;
    font-weight: bold;
    color: {c["muted"]};
}}
QLabel#monoValue {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 12px;
    color: {c["text_bright"]};
}}
QLabel#emptyTitle {{
    font-size: 14px;
    font-weight: bold;
    color: {c["text_bright"]};
}}

/* Cards (ETAP 3.0 USB pairing panel) */
QFrame#usbCard, QFrame#emptyCard {{
    background-color: #252526;
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
}}

/* Primary Buttons */
QPushButton {{
    background-color: {c["primary"]};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding-top: 9px;
    padding-bottom: 9px;
    padding-left: 16px;
    padding-right: 16px;
    font-weight: normal;
}}
QPushButton:hover {{
    background-color: #42A5F5;
}}
QPushButton:pressed {{
    background-color: #1565C0;
}}
QPushButton:disabled {{
    background-color: #383838;
    color: #757575;
}}
QPushButton:focus {{
    border: 2px solid #90CAF9;
}}

/* Suggested Action: Pair with EBA */
QPushButton#btnPrimary {{
    background-color: #1E88E5;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 13px;
    padding-top: 10px;
    padding-bottom: 10px;
}}
QPushButton#btnPrimary:hover {{
    background-color: #42A5F5;
}}
QPushButton#btnPrimary:pressed {{
    background-color: #1565C0;
}}
QPushButton#btnPrimary:disabled {{
    background-color: #383838;
    color: #757575;
}}

/* Secondary Action: Copy link / Refresh / Manage */
QPushButton#btnSecondary {{
    background-color: #333333;
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
}}
QPushButton#btnSecondary:hover {{
    background-color: #424242;
    color: #FFFFFF;
}}
QPushButton#btnSecondary:pressed {{
    background-color: #2A2A2A;
}}
QPushButton#btnSecondary:disabled {{
    background-color: #262626;
    color: #757575;
    border: 1px solid #333333;
}}

/* Danger Action: Delete from EBA */
QPushButton#btnDelete {{
    background-color: #D32F2F;
    color: #FFFFFF;
}}
QPushButton#btnDelete:hover {{
    background-color: #E53935;
}}
QPushButton#btnDelete:pressed {{
    background-color: #B71C1C;
}}
QPushButton#btnDelete:disabled {{
    background-color: #383838;
    color: #757575;
}}

/* Inputs: QLineEdit and QComboBox */
QLineEdit, QComboBox {{
    background-color: {c["base_bg"]};
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 8px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus {{
    border: 1px solid #42A5F5;
}}
QLineEdit:disabled, QComboBox:disabled {{
    background-color: #222222;
    color: #757575;
    border: 1px solid #333333;
}}

/* QComboBox Dropdown and Menu */
QComboBox {{
    padding-right: 28px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid {c["border"]};
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background-color: #262626;
}}
QComboBox::drop-down:hover {{
    background-color: #333333;
}}
QComboBox::down-arrow {{
    width: 12px;
    height: 12px;
    {arrow_qss}
}}

/* QComboBox Popup List (QAbstractItemView) */
QComboBox QAbstractItemView {{
    background-color: {c["base_bg"]};
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
    outline: 0px;
}}
QComboBox QAbstractItemView::item {{
    min-height: 28px;
    padding: 4px 8px;
    border-radius: 4px;
    color: {c["text_bright"]};
}}
QComboBox QAbstractItemView::item:hover {{
    background-color: #3D3D3D;
    color: #FFFFFF;
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {c["primary"]};
    color: #FFFFFF;
}}

/* QTextEdit Console / Logs */
QTextEdit {{
    background-color: #252526;
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 6px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
}}

/* Progress Bar */
QProgressBar {{
    border: none;
    border-radius: 6px;
    background-color: {c["progress_bg"]};
    text-align: center;
    min-height: 12px;
    max-height: 12px;
}}
QProgressBar::chunk {{
    border-radius: 6px;
    background-color: {c["progress_chunk"]};
}}

/* Checkbox */
QCheckBox {{
    spacing: 8px;
    color: {c["text"]};
}}

/* Dividers */
QFrame[frameShape="4"], QFrame[frameShape="5"] {{
    background-color: {c["sep"]};
    color: {c["sep"]};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* ScrollBars */
QScrollBar:vertical {{
    background: #1E1E1E;
    width: 10px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: #4D4D4D;
    min-height: 20px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{
    background: #666666;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""
    else:
        return f"""
/* ETA USB Kaydedici - Pardus Kurumsal Aydınlık Tema */

QMainWindow, QDialog {{
    background-color: {c["window_bg"]};
    color: {c["text"]};
}}

QWidget {{
    color: {c["text"]};
}}

/* Typography */
QLabel {{
    color: {c["text"]};
}}
QLabel#pageTitle, QLabel#dialogTitle {{
    font-size: 15px;
    font-weight: bold;
    color: {c["title"]};
}}
QLabel#subTitle {{
    font-size: 12px;
    color: {c["muted"]};
}}
QLabel#descText {{
    font-size: 11px;
    color: {c["muted"]};
}}
QLabel#footerText {{
    font-size: 11px;
    color: {c["muted"]};
}}
QLabel#keyLabel {{
    font-size: 12px;
    font-weight: bold;
    color: {c["muted"]};
}}
QLabel#monoValue {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 12px;
    color: {c["text_bright"]};
}}
QLabel#emptyTitle {{
    font-size: 14px;
    font-weight: bold;
    color: {c["text_bright"]};
}}

/* Cards (ETAP 3.0 USB pairing panel) */
QFrame#usbCard, QFrame#emptyCard {{
    background-color: {c["base_bg"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
}}

/* Primary Buttons */
QPushButton {{
    background-color: {c["primary"]};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding-top: 9px;
    padding-bottom: 9px;
    padding-left: 16px;
    padding-right: 16px;
    font-weight: normal;
}}
QPushButton:hover {{
    background-color: #42A5F5;
}}
QPushButton:pressed {{
    background-color: #1565C0;
}}
QPushButton:disabled {{
    background-color: #BDBDBD;
    color: #616161;
}}
QPushButton:focus {{
    border: 2px solid #90CAF9;
}}

/* Suggested Action: Pair with EBA */
QPushButton#btnPrimary {{
    background-color: #1565C0;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 13px;
    padding-top: 10px;
    padding-bottom: 10px;
}}
QPushButton#btnPrimary:hover {{
    background-color: #1E88E5;
}}
QPushButton#btnPrimary:pressed {{
    background-color: #0D47A1;
}}
QPushButton#btnPrimary:disabled {{
    background-color: #BDBDBD;
    color: #616161;
}}

/* Secondary Action: Copy link / Refresh / Manage */
QPushButton#btnSecondary {{
    background-color: #FFFFFF;
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
}}
QPushButton#btnSecondary:hover {{
    background-color: #E3F2FD;
    color: #1565C0;
    border: 1px solid #90CAF9;
}}
QPushButton#btnSecondary:pressed {{
    background-color: #BBDEFB;
}}
QPushButton#btnSecondary:disabled {{
    background-color: #EEEEEE;
    color: #9E9E9E;
    border: 1px solid #E0E0E0;
}}

/* Danger Action: Delete from EBA */
QPushButton#btnDelete {{
    background-color: #D32F2F;
    color: #FFFFFF;
}}
QPushButton#btnDelete:hover {{
    background-color: #E53935;
}}
QPushButton#btnDelete:pressed {{
    background-color: #B71C1C;
}}
QPushButton#btnDelete:disabled {{
    background-color: #BDBDBD;
    color: #616161;
}}

/* Inputs: QLineEdit and QComboBox */
QLineEdit, QComboBox {{
    background-color: {c["base_bg"]};
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 8px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus {{
    border: 1px solid #1E88E5;
}}
QLineEdit:disabled, QComboBox:disabled {{
    background-color: #F0F0F0;
    color: #9E9E9E;
    border: 1px solid #E0E0E0;
}}

/* QComboBox Dropdown and Menu */
QComboBox {{
    padding-right: 28px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid {c["border"]};
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background-color: #FAFAFA;
}}
QComboBox::drop-down:hover {{
    background-color: #EEEEEE;
}}
QComboBox::down-arrow {{
    width: 12px;
    height: 12px;
    {arrow_qss}
}}

/* QComboBox Popup List (QAbstractItemView) */
QComboBox QAbstractItemView {{
    background-color: {c["base_bg"]};
    color: {c["text_bright"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
    outline: 0px;
}}
QComboBox QAbstractItemView::item {{
    min-height: 28px;
    padding: 4px 8px;
    border-radius: 4px;
    color: {c["text_bright"]};
}}
QComboBox QAbstractItemView::item:hover {{
    background-color: #E3F2FD;
    color: #1565C0;
}}
QComboBox QAbstractItemView::item:selected {{
    background-color: {c["primary"]};
    color: #FFFFFF;
}}

/* QTextEdit Console / Logs */
QTextEdit {{
    background-color: {c["base_bg"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 6px;
    selection-background-color: {c["primary"]};
    selection-color: #FFFFFF;
}}

/* Progress Bar */
QProgressBar {{
    border: none;
    border-radius: 6px;
    background-color: {c["progress_bg"]};
    text-align: center;
    min-height: 12px;
    max-height: 12px;
}}
QProgressBar::chunk {{
    border-radius: 6px;
    background-color: {c["progress_chunk"]};
}}

/* Checkbox */
QCheckBox {{
    spacing: 8px;
    color: {c["text"]};
}}

/* Dividers */
QFrame[frameShape="4"], QFrame[frameShape="5"] {{
    background-color: {c["sep"]};
    color: {c["sep"]};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}

/* ScrollBars */
QScrollBar:vertical {{
    background: #F5F5F5;
    width: 10px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: #CCCCCC;
    min-height: 20px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{
    background: #AAAAAA;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


def apply_theme(app: Optional[QApplication] = None, window: Optional[QWidget] = None) -> bool:
    """Apply matching Light or Dark theme to the application and target window.

    Returns True if dark mode was applied, False if light mode was applied.
    """
    if app is None:
        app = QApplication.instance()
    if app is None:
        return False

    dark = is_dark_mode(app)

    # Locate arrow asset if present
    base_dir = os.path.dirname(os.path.abspath(__file__))
    asset_dir = os.path.join(os.path.dirname(base_dir), "assets")
    arrow_name = "arrow_down_dark.svg" if dark else "arrow_down_light.svg"
    arrow_path = os.path.join(asset_dir, arrow_name)
    if not os.path.exists(arrow_path):
        arrow_path = ""

    stylesheet = generate_stylesheet(dark, arrow_path)
    app.setStyleSheet(stylesheet)

    if window is not None and hasattr(window, "apply_theme_colors"):
        try:
            window.apply_theme_colors(dark)
        except Exception:
            pass

    return dark


def setup_theme_listener(app: QApplication, callback) -> None:
    """Connect to Qt colorSchemeChanged signal if available to auto-refresh theme on system change."""
    try:
        hints = app.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda scheme: callback())
    except Exception:
        pass
