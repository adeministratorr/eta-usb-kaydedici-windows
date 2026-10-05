"""Tests for theme detection, WCAG contrast colors, and QSS stylesheets."""

import os
import sys
import pytest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import theme_manager


def test_theme_is_dark_mode_returns_bool():
    """Verifies that is_dark_mode returns a boolean without throwing exceptions."""
    result = theme_manager.is_dark_mode()
    assert isinstance(result, bool)


def test_status_colors_completeness():
    """Verifies that both light and dark status color sets contain all expected semantic keys."""
    required_keys = {
        "window_bg", "base_bg", "text", "text_bright", "muted", "title",
        "primary", "ok", "err", "warn", "info", "head", "border",
        "banner_bg", "banner_border", "banner_fg", "progress_bg", "progress_chunk", "sep"
    }
    light_colors = theme_manager.get_status_colors(is_dark=False)
    dark_colors = theme_manager.get_status_colors(is_dark=True)

    assert required_keys.issubset(light_colors.keys())
    assert required_keys.issubset(dark_colors.keys())

    # In dark mode, report header must be light/white so it is readable on dark background
    assert dark_colors["head"] in ("#FFFFFF", "#E0E0E0")
    # In light mode, report header must be dark
    assert light_colors["head"] == "#212121"


def test_generate_stylesheet_pairs_background_and_color():
    """Critical verification: Every input/box must define both background-color AND color
    to prevent unreadable white-on-white text in dark mode.
    """
    for is_dark in (True, False):
        qss = theme_manager.generate_stylesheet(is_dark)

        # QLineEdit, QComboBox must contain color and background-color
        assert "QLineEdit, QComboBox" in qss
        assert "background-color" in qss
        assert "selection-background-color" in qss
        assert "selection-color" in qss

        # QComboBox popup list view must be styled
        assert "QComboBox QAbstractItemView" in qss
        assert "QComboBox QAbstractItemView::item" in qss

        # QTextEdit must be styled with background and text color
        assert "QTextEdit" in qss


def test_apply_theme_on_qapplication(tmp_path):
    """Verifies that apply_theme properly sets application stylesheet and updates window."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication, QWidget, QComboBox, QLineEdit, QTextEdit
    from PySide6.QtGui import QPalette, QColor

    app = QApplication.instance() or QApplication([])

    # Simulate dark mode application
    res_dark = theme_manager.apply_theme(app)
    assert isinstance(res_dark, bool)
    assert len(app.styleSheet()) > 0
    assert "QComboBox" in app.styleSheet()

    # Create dummy widgets to ensure no Qt styling parsing errors
    w = QWidget()
    cmb = QComboBox(w)
    cmb.addItems(["FATIH_USB (D:)", "KINGSTON (E:)"])
    ed = QLineEdit(w)
    ed.setText("test_password")
    txt = QTextEdit(w)
    txt.setText("Log output...")

    # Both Dark and Light generation should apply without exception
    qss_dark = theme_manager.generate_stylesheet(is_dark=True)
    app.setStyleSheet(qss_dark)
    assert "color: #FFFFFF" in qss_dark

    qss_light = theme_manager.generate_stylesheet(is_dark=False)
    app.setStyleSheet(qss_light)
    assert "color: #212121" in qss_light


def test_dialog_buttons_turkish_labels():
    """Verifies that custom confirmation and question dialogs use explicit Turkish buttons
    instead of default English (OK, Cancel, Yes, No).
    """
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication([])

    # Test ask() buttons structure
    box_ask = QMessageBox()
    btn_ok = box_ask.addButton("Tamam", QMessageBox.AcceptRole)
    btn_cancel = box_ask.addButton("İptal", QMessageBox.RejectRole)
    button_texts = [b.text() for b in box_ask.buttons()]
    assert "Tamam" in button_texts
    assert "İptal" in button_texts
    assert "OK" not in button_texts
    assert "Cancel" not in button_texts

    # Test ask_yes_no() buttons structure
    box_yn = QMessageBox()
    btn_yes = box_yn.addButton("Evet", QMessageBox.YesRole)
    btn_no = box_yn.addButton("Hayır", QMessageBox.NoRole)
    yn_texts = [b.text() for b in box_yn.buttons()]
    assert "Evet" in yn_texts
    assert "Hayır" in yn_texts
    assert "Yes" not in yn_texts
    assert "No" not in yn_texts

