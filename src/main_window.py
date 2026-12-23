"""Qt main window for ETA USB Kaydedici (Windows).

Updated for ETAP 3.0 backend parity:
- eta-usb-register 3.0.1 (USB UUID/iSerial detection, browser-based EBA pairing,
  copy link, duplicate browser launch guard, in-UI read error reporting)
- eta-usb-login 0.6.1 (board-side /api/usb-login verification)

Windows-specific features preserved:
- School-wide OTP (PIN) deployment via ETAP Sungur fleet server
- USB & PC malware/shortcut virus cleaning
- System-aware Dark/Light theme and full Turkish dialog localization
"""

import html
import os
import sys

# Prevent Chromium sandbox crashes in elevated Windows sessions (used by OTP EBA login)
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import (
    QCoreApplication,
    QSettings,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineProfile
    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False

import dpapi_win
import eba_client
import eba_errors
import flash_verify
import otp_manager
import sungur_client
import theme_manager
import usb_manager_win
import virus_cleaner

APP_VERSION = "2.0.1"
UPSTREAM_REGISTER_VERSION = "3.0.1"
UPSTREAM_LOGIN_VERSION = "0.6.1"

PAGE_START = 0
PAGE_SPINNER = 1
PAGE_OTP = 2


class Worker(QThread):
    """Generic background thread worker; UI widgets are only touched in slots."""

    done = Signal(bool, object)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self):
        try:
            payload = self._fn(*self._args, **self._kwargs)
        except Exception as exc:
            self.done.emit(False, exc)
        else:
            self.done.emit(True, payload)


# --- Non-Qt backend helpers (executed inside Worker threads) ---

def _close_session(s):
    try:
        s.close()
    except Exception:
        pass


def _backend_teacher_info(info_url):
    s = eba_client.new_session()
    try:
        return eba_client.get_teacher_info(info_url, session=s)
    finally:
        _close_session(s)


def _backend_open_browser(url):
    return usb_manager_win.open_browser(url)


def _backend_verify(dev):
    s = eba_client.new_session()
    try:
        return flash_verify.verify_flash(dev, check_server=True, session=s)
    finally:
        _close_session(s)


def _backend_scan_flash(mp, label):
    return virus_cleaner.scan_flash(mp, volume_label=label)


def _backend_clean_flash(mp, label):
    return virus_cleaner.clean_flash(mp, volume_label=label)


def _backend_scan_pc():
    try:
        import pythoncom
        pythoncom.CoInitialize()
        _com = True
    except Exception:
        _com = False
    try:
        return virus_cleaner.scan_pc()
    finally:
        if _com:
            try:
                import pythoncom
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _backend_clean_pc(scan):
    try:
        import pythoncom
        pythoncom.CoInitialize()
        _com = True
    except Exception:
        _com = False
    try:
        return virus_cleaner.clean_pc(scan)
    finally:
        if _com:
            try:
                import pythoncom
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _backend_test_sungur(sungur_url, token):
    return sungur_client.check_sungur_connection(sungur_url, token)


def _backend_deploy_otp(sungur_url, token, ebaid, username, secret, full_name, dry_run):
    return sungur_client.deploy_otp_to_sungur(
        base_url=sungur_url,
        token=token,
        ebaid=ebaid,
        username=username,
        secret=secret,
        full_name=full_name,
        dry_run=dry_run,
    )


def app_asset(name):
    """Resolve asset path for both PyInstaller onefile (_MEIPASS) and source runs."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "assets", name)
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "assets",
        name,
    )


def app_icon():
    path = app_asset("logo.png")
    return QIcon(path) if os.path.exists(path) else QIcon()


class EbaLoginDialog(QDialog):
    """Embedded EBA login dialog used to authenticate teacher identity for Sungur OTP."""

    login_done = Signal(str, str)  # token, info_url

    DESKTOP_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("EBA Giriş")
        self.resize(960, 680)
        self.token = ""
        self.view = None
        self._loaded_once = False
        self._retry_attempted = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        _is_dark = theme_manager.is_dark_mode()
        _c = theme_manager.get_status_colors(_is_dark)

        top_bar = QHBoxLayout()
        header_vbox = QVBoxLayout()
        head = QLabel("EBA Girişi")
        head.setObjectName("dialogTitle")
        header_vbox.addWidget(head)

        sub = QLabel("Aşağıdaki pencereden EBA Hesabınıza giriş yapınız:")
        sub.setObjectName("subTitle")
        header_vbox.addWidget(sub)
        top_bar.addLayout(header_vbox, 1)

        self.btn_reload = QPushButton("🔄 Yenile")
        self.btn_reload.setToolTip("Sayfayı yeniden yükle")
        self.btn_reload.clicked.connect(self._do_reload)
        top_bar.addWidget(self.btn_reload)

        layout.addLayout(top_bar)

        self.progress_bar = QProgressBar(self)
        self.progress_bar.setFixedHeight(3)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ border: none; background-color: {_c['progress_bg']}; }} "
            f"QProgressBar::chunk {{ background-color: {_c['primary']}; }}"
        )
        layout.addWidget(self.progress_bar)

        self.error_banner = QWidget(self)
        self.error_banner.setStyleSheet(
            f"background-color: {_c['banner_bg']}; border: 1px solid {_c['banner_border']}; "
            f"border-radius: 4px; padding: 6px;"
        )
        err_layout = QHBoxLayout(self.error_banner)
        err_layout.setContentsMargins(8, 4, 8, 4)
        self.lbl_error = QLabel(
            "⚠️ EBA Giriş Sayfası yüklenemedi. Lütfen internet bağlantınızı kontrol ediniz.",
            self.error_banner,
        )
        self.lbl_error.setStyleSheet(
            f"color: {_c['banner_fg']}; font-weight: bold; font-size: 11px;"
        )
        err_layout.addWidget(self.lbl_error, 1)
        self.btn_retry = QPushButton("🔄 Yeniden Dene", self.error_banner)
        self.btn_retry.clicked.connect(self._do_reload)
        err_layout.addWidget(self.btn_retry)
        self.error_banner.setVisible(False)
        layout.addWidget(self.error_banner)

        if not HAS_WEBENGINE:
            msg = QLabel(
                "QtWebEngine kurulu değil. EBA girişi için gerekli.\n\n"
                "Çözüm:\n"
                "pip install PySide6-Addons\n"
                "olmazsa:\n"
                "pip install --force-reinstall PySide6"
            )
            msg.setWordWrap(True)
            msg.setStyleSheet(f"color: {_c['err']}; padding: 16px; font-size: 12px;")
            layout.addWidget(msg, 1)
            btn_close = QPushButton("Kapat")
            btn_close.clicked.connect(self.reject)
            layout.addWidget(btn_close)
            return

        self.view = QWebEngineView(self)
        self.profile = None
        try:
            page = self.view.page()
            if page:
                self.profile = page.profile()
                if self.profile:
                    if hasattr(QWebEngineProfile, "HttpCacheType"):
                        self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
                    elif hasattr(QWebEngineProfile, "NoCache"):
                        self.profile.setHttpCacheType(QWebEngineProfile.NoCache)

                    if hasattr(QWebEngineProfile, "PersistentCookiesPolicy"):
                        self.profile.setPersistentCookiesPolicy(
                            QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies
                        )
                    elif hasattr(QWebEngineProfile, "NoPersistentCookies"):
                        self.profile.setPersistentCookiesPolicy(
                            QWebEngineProfile.NoPersistentCookies
                        )

                    self.profile.setHttpUserAgent(self.DESKTOP_USER_AGENT)

                if hasattr(page, "certificateError"):
                    page.certificateError.connect(self._on_cert_error)
        except Exception:
            pass

        self.view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.view.loadProgress.connect(self._on_load_progress)
        self.view.loadFinished.connect(self._on_load_finished)
        self.view.urlChanged.connect(self._on_url)
        layout.addWidget(self.view, 1)

        QTimer.singleShot(0, self._initial_load)

    def _initial_load(self):
        if self.view and not self._loaded_once:
            self.progress_bar.setVisible(True)
            self.progress_bar.setValue(15)
            self.view.load(QUrl(eba_errors.EBA_URL))

    def _do_reload(self):
        self.error_banner.setVisible(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(10)
        if self.view:
            self.view.reload()

    def _on_load_progress(self, progress):
        self.progress_bar.setVisible(progress < 100)
        self.progress_bar.setValue(progress)

    def _on_load_finished(self, ok):
        self.progress_bar.setVisible(False)
        if ok:
            self._loaded_once = True
            self.error_banner.setVisible(False)
        else:
            if not self.token:
                if not self._retry_attempted:
                    self._retry_attempted = True
                    QTimer.singleShot(250, self._do_reload)
                    return
                self.error_banner.setVisible(True)
            else:
                self.error_banner.setVisible(False)

    def _on_cert_error(self, error):
        """Allow MEB/EBA/e-Devlet SSL certificate anomalies using strict host matching."""
        try:
            host = error.url().host().lower().strip().rstrip(".")
            allowed = ("eba.gov.tr", "meb.gov.tr", "turkiye.gov.tr", "etap.org.tr")
            if host and any(host == h or host.endswith("." + h) for h in allowed):
                error.acceptCertificate()
                return True
        except Exception:
            pass
        return False

    def _clear_session(self):
        """Clear cookies and HTTP cache to prevent account persistence on shared PCs."""
        try:
            if self.profile:
                self.profile.clearHttpCache()
                self.profile.cookieStore().deleteAllCookies()
            else:
                prof = QWebEngineProfile.defaultProfile()
                if prof:
                    prof.clearHttpCache()
                    prof.cookieStore().deleteAllCookies()
        except Exception:
            pass

    def _on_url(self, url):
        s = url.toString()
        token = eba_errors.parse_eba_redirect(s)
        if token:
            self.token = token
            self._clear_session()
            self.login_done.emit(token, s)
            self.accept()

    def reject(self):
        self._clear_session()
        super().reject()

    def closeEvent(self, event):
        self._clear_session()
        super().closeEvent(event)


class SungurSettingsDialog(QDialog):
    """Configuration dialog for Sungur fleet management server URL and admin token."""

    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        self.setWindowTitle("Sungur Sunucu Ayarları")
        self.resize(520, 320)
        self.settings = settings
        layout = QVBoxLayout(self)

        title = QLabel("⚙️ ETAP Sungur Sunucu Yapılandırması")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        desc = QLabel(
            "Okul akıllı tahtalarına dinamik OTP anahtarı dağıtmak için kullanılan "
            "merkezi Sungur sunucu adresi ve yönetici erişim token'ını buradan ayarlayabilirsiniz.\n"
            "🌐 MEB FATİH Ağı: İdari Ağ (192.168.0-7.*) ve Etkileşimli Tahta Ağı (10.*) tam uyumludur.\n"
            "Ayarlar 'sungur.ini' dosyasında DPAPI ile güvenle saklanır."
        )
        desc.setWordWrap(True)
        desc.setObjectName("descText")
        layout.addWidget(desc)

        form = QFormLayout()
        url_layout = QHBoxLayout()
        self.ed_url = QLineEdit(self)
        saved_url = (
            self.settings.value("sungur_url", sungur_client.DEFAULT_SUNGUR_URL)
            if self.settings
            else sungur_client.DEFAULT_SUNGUR_URL
        )
        self.ed_url.setText(saved_url)
        self.ed_url.setPlaceholderText(
            "http://192.168.0.67:8080 (İdari Ağ) veya https://192.168.0.67:8443"
        )
        url_layout.addWidget(self.ed_url, 1)

        self.btn_discover = QPushButton("🔎 Ağda Bul")
        self.btn_discover.setToolTip(
            "Ağdaki Sungur sunucusunu ve portunu otomatik keşfet (UDP 7889 ve Multi-Port Taraması)"
        )
        self.btn_discover.clicked.connect(self._do_discover)
        url_layout.addWidget(self.btn_discover)

        form.addRow("Sunucu URL / IP:", url_layout)

        self.ed_candidates = QLineEdit(self)
        saved_cands = self.settings.value("candidate_ips", "") if self.settings else ""
        self.ed_candidates.setText(saved_cands)
        self.ed_candidates.setPlaceholderText(
            "Örn: 192.168.0.67, 192.168.1.50 (Boş ise varsayılanlar kullanılır)"
        )
        self.ed_candidates.setToolTip(
            "Ağ taramasında öncelikle yoklanacak özel idari sunucu IP adresleri (virgülle ayrılmış)"
        )
        form.addRow("Aday IP'ler (Opsiyonel):", self.ed_candidates)

        tok_layout = QHBoxLayout()
        self.ed_token = QLineEdit(self)
        self.ed_token.setEchoMode(QLineEdit.Password)
        raw_token = self.settings.value("sungur_token", "") if self.settings else ""
        saved_token = dpapi_win.unprotect_secret(raw_token)
        self.ed_token.setText(saved_token)
        self.ed_token.setPlaceholderText("Yönetici Token'ı (X-Admin-Token)")
        tok_layout.addWidget(self.ed_token, 1)

        self.btn_toggle_tok = QPushButton("👁 Göster")
        self.btn_toggle_tok.setFixedWidth(80)
        self.btn_toggle_tok.clicked.connect(self._toggle_token_visibility)
        tok_layout.addWidget(self.btn_toggle_tok)

        form.addRow("Yönetici Token:", tok_layout)
        layout.addLayout(form)

        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        btn_row = QHBoxLayout()
        self.btn_test = QPushButton("🔍 Bağlantıyı Test Et")
        self.btn_test.clicked.connect(self._do_test)
        btn_row.addWidget(self.btn_test)
        btn_row.addStretch(1)

        self.btn_save = QPushButton("💾 Kaydet")
        self.btn_save.setStyleSheet(
            "background-color: #2E7D32; color: white; font-weight: bold; padding: 6px 16px;"
        )
        self.btn_save.clicked.connect(self._do_save)
        btn_row.addWidget(self.btn_save)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        layout.addLayout(btn_row)

    def _toggle_token_visibility(self):
        if self.ed_token.echoMode() == QLineEdit.Password:
            self.ed_token.setEchoMode(QLineEdit.Normal)
            self.btn_toggle_tok.setText("🔒 Gizle")
        else:
            self.ed_token.setEchoMode(QLineEdit.Password)
            self.btn_toggle_tok.setText("👁 Göster")

    def _do_discover(self):
        hint = self.ed_url.text().strip()
        custom_cands = self.ed_candidates.text().strip()
        if custom_cands and self.settings:
            self.settings.setValue("candidate_ips", custom_cands)
            self.settings.sync()

        _c = theme_manager.get_status_colors(theme_manager.is_dark_mode())
        self.lbl_status.setStyleSheet(f"color: {_c['info']};")
        self.lbl_status.setText(
            "Ağdaki Sungur sunucusu taranıyor (UDP 7889 & 8443, 8080, 443)..."
        )
        self.btn_discover.setEnabled(False)
        self.btn_test.setEnabled(False)
        QApplication.processEvents()

        w = Worker(sungur_client.discover_sungur_server, timeout=2.5, hint_url=hint)
        self._disc_worker = w
        w.done.connect(self._on_discover_done)
        w.finished.connect(w.deleteLater)
        w.start()

    def _on_discover_done(self, ok, result):
        self.btn_discover.setEnabled(True)
        self.btn_test.setEnabled(True)
        self._disc_worker = None
        _c = theme_manager.get_status_colors(theme_manager.is_dark_mode())
        if ok and result and isinstance(result, dict):
            found_url = result.get("url", "")
            proto = result.get("protocol", "http").upper()
            port = result.get("port")
            source = (
                "UDP Beacon/Probe"
                if result.get("source") == "udp_discovery"
                else "TCP Port Taraması"
            )
            self.ed_url.setText(found_url)
            self.lbl_status.setStyleSheet(f"color: {_c['ok']}; font-weight: bold;")
            self.lbl_status.setText(
                f"✓ Sungur sunucusu bulundu: {found_url} (Port: {port} {proto}, {source})"
            )
        else:
            self.lbl_status.setStyleSheet(f"color: {_c['warn']}; font-weight: bold;")
            self.lbl_status.setText(
                "○ Ağda aktif Sungur sunucusu bulunamadı. Lütfen sunucunun açık ve aynı yerel ağda olduğundan emin olun."
            )

    def _do_test(self):
        url = self.ed_url.text().strip() or sungur_client.DEFAULT_SUNGUR_URL
        token = self.ed_token.text().strip()
        _c = theme_manager.get_status_colors(theme_manager.is_dark_mode())
        self.lbl_status.setStyleSheet(f"color: {_c['info']};")
        self.lbl_status.setText("Sungur sunucusu test ediliyor...")
        self.btn_test.setEnabled(False)
        QApplication.processEvents()

        ok, msg, _ = sungur_client.check_sungur_connection(url, token)
        self.btn_test.setEnabled(True)
        if ok:
            self.lbl_status.setStyleSheet(f"color: {_c['ok']}; font-weight: bold;")
            self.lbl_status.setText(f"✓ {msg}")
        else:
            self.lbl_status.setStyleSheet(f"color: {_c['err']}; font-weight: bold;")
            self.lbl_status.setText(f"✗ {msg}")

    def _do_save(self):
        url = self.ed_url.text().strip() or sungur_client.DEFAULT_SUNGUR_URL
        token = self.ed_token.text().strip()
        candidate_ips = self.ed_candidates.text().strip()
        if self.settings:
            self.settings.setValue("sungur_url", url)
            enc_token = dpapi_win.protect_secret(token)
            if enc_token is not None:
                self.settings.setValue("sungur_token", enc_token)
            self.settings.setValue("candidate_ips", candidate_ips)
            self.settings.sync()
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, base_url: str | None = None):
        super().__init__()
        self.setWindowTitle("ETA USB Kayıt")
        self.setWindowIcon(app_icon())
        self.resize(660, 720)

        self.base_url = (base_url or "").strip() or usb_manager_win.get_register_base_url()
        self.token = ""
        self.teacher = None
        self.devices: list[dict] = []
        self.current_device: dict | None = None
        self._last_usb_error = ""
        self._usb_status_kind = "muted"
        self._opening_browser = False
        self._browser_device: dict | None = None
        self._browser_worker = None
        self._worker = None
        self._theme_is_dark = theme_manager.is_dark_mode()

        # Config file: %APPDATA%/SelcukluMTAL/EtaUsbKaydedici/sungur.ini
        cfg_dir = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        if not cfg_dir:
            cfg_dir = os.path.join(os.path.expanduser("~"), ".config", "EtaUsbKaydedici")
        os.makedirs(cfg_dir, exist_ok=True)
        ini_path = os.path.join(cfg_dir, "sungur.ini")
        self.settings = QSettings(ini_path, QSettings.IniFormat)

        # One-time migration from legacy Windows Registry settings
        try:
            old_reg = QSettings("SelcukluMTAL", "EtaUsbKaydedici")
            if old_reg.contains("sungur_url") and not self.settings.contains("sungur_url"):
                old_url = old_reg.value("sungur_url", "")
                old_tok = old_reg.value("sungur_token", "")
                if old_url:
                    self.settings.setValue("sungur_url", old_url)
                if old_tok:
                    self.settings.setValue("sungur_token", old_tok)
                self.settings.sync()
                old_reg.clear()
        except Exception:
            pass

        self.otp_secret = ""

        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)

        # Top utility bar
        top = QHBoxLayout()
        self.btn_manage_usb = QPushButton("🌐 Kayıtlı USB'lerim")
        self.btn_manage_usb.setObjectName("btnSecondary")
        self.btn_manage_usb.setToolTip(
            "EBA üzerindeki kayıtlı USB belleklerinizi görüntülemek veya eşleştirmeyi kaldırmak için tarayıcıda açar"
        )
        self.btn_manage_usb.clicked.connect(self.on_manage_usb_clicked)
        top.addWidget(self.btn_manage_usb)

        top.addStretch(1)

        self.btn_sungur_settings = QPushButton("⚙️ Sungur Ayarları")
        self.btn_sungur_settings.setToolTip(
            "Okul Sungur filo yönetim sunucusu IP ve token ayarları"
        )
        self.btn_sungur_settings.clicked.connect(self.show_sungur_settings)
        top.addWidget(self.btn_sungur_settings)

        self.btn_about = QPushButton("Hakkında")
        self.btn_about.clicked.connect(self.show_about)
        top.addWidget(self.btn_about)
        outer.addLayout(top)

        self.stack = QStackedWidget(self)
        outer.addWidget(self.stack, 1)

        self.page_start = self._build_start_page()
        self.page_spinner = self._build_spinner_page()
        self.page_otp = self._build_otp_page()
        self.stack.addWidget(self.page_start)    # 0: start (ETAP 3.0 pairing + tools)
        self.stack.addWidget(self.page_spinner)  # 1: spinner
        self.stack.addWidget(self.page_otp)      # 2: otp

        footer = QLabel(
            "Orijinal Pardus uygulamasından Selçuklu MTAL Bilişim Teknolojileri Alanı tarafından uyarlanmıştır."
        )
        footer.setObjectName("footerText")
        footer.setAlignment(Qt.AlignCenter)
        outer.addWidget(footer)

        # Hotplug polling timer (active on main screen)
        try:
            self._usb_timer = QTimer(self)
            self._usb_timer.setInterval(2000)
            self._usb_timer.timeout.connect(self._auto_refresh_usb)
            self._usb_timer.start()
        except Exception:
            self._usb_timer = None

        self._sungur_probe_worker = None
        try:
            self._sungur_timer = QTimer(self)
            self._sungur_timer.setInterval(12000)
            self._sungur_timer.timeout.connect(self.check_sungur_availability)
            self._sungur_timer.start()
        except Exception:
            self._sungur_timer = None

        self.show_start()
        self.refresh_usb()

        try:
            if virus_cleaner._on_win() and not virus_cleaner.is_admin():
                self.log(
                    "Not: yönetici modunda çalışmıyor; makine-geneli öğeler salt-okunur listelenir."
                )
        except Exception:
            pass

    def closeEvent(self, event):
        """Stop periodic timers cleanly before closing the window."""
        for timer in (self._usb_timer, self._sungur_timer):
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass
        super().closeEvent(event)

    def apply_theme_colors(self, is_dark: bool):
        """Update dynamic status label colors when OS theme changes."""
        try:
            self._theme_is_dark = is_dark
            c = theme_manager.get_status_colors(is_dark)
            if hasattr(self, "lbl_otp_status"):
                if not hasattr(self, "btn_otp") or not self.btn_otp.isEnabled():
                    self.lbl_otp_status.setStyleSheet(
                        f"color: {c['muted']}; font-size: 11px;"
                    )
                else:
                    self.lbl_otp_status.setStyleSheet(
                        f"color: {c['ok']}; font-size: 11px; font-weight: bold;"
                    )
            self._apply_usb_status_style()
            self._apply_empty_state_style()
        except Exception:
            pass

    def _title(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("pageTitle")
        f = QFont()
        f.setBold(True)
        f.setPointSize(14)
        lbl.setFont(f)
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def _sep(self):
        f = QFrame()
        f.setFrameShape(QFrame.HLine)
        return f

    def _build_start_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setSpacing(10)

        # Header with logo & title
        header_row = QHBoxLayout()
        header_row.addStretch(1)
        logo = QLabel()
        pix = QPixmap(app_asset("logo.png"))
        if not pix.isNull():
            logo.setPixmap(pix.scaled(52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            header_row.addWidget(logo)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_lbl = self._title("ETA USB Kayıt")
        title_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        title_col.addWidget(title_lbl)
        sub = QLabel("ETAP Akıllı Tahta USB Eşleştirme")
        sub.setObjectName("subTitle")
        title_col.addWidget(sub)
        header_row.addLayout(title_col)
        header_row.addStretch(1)
        lay.addLayout(header_row)

        # ETAP 3.0 USB Pairing Area (empty vs device details stack)
        self.usb_stack = QStackedWidget()
        self.usb_stack.addWidget(self._build_usb_empty_card())  # 0: empty / read error
        self.usb_stack.addWidget(self._build_usb_main_card())   # 1: device details
        lay.addWidget(self.usb_stack)

        # Sungur OTP section (Windows school network feature)
        row_otp = QVBoxLayout()
        row_otp.setSpacing(4)
        self.btn_otp = QPushButton("🔑 Okul Tahtalarına OTP (PIN) Tanımla (Sungur)")
        self.btn_otp.setStyleSheet("font-weight: bold; padding: 7px; font-size: 13px;")
        self.btn_otp.setEnabled(False)
        self.btn_otp.setToolTip("Okul ağındaki Sungur sunucusu kontrol ediliyor...")
        self.btn_otp.clicked.connect(self.on_btn_otp_clicked)
        row_otp.addWidget(self.btn_otp)

        _c = theme_manager.get_status_colors(self._theme_is_dark)
        self.lbl_otp_status = QLabel("○ Sungur bağlantısı kontrol ediliyor...")
        self.lbl_otp_status.setAlignment(Qt.AlignCenter)
        self.lbl_otp_status.setStyleSheet(f"color: {_c['muted']}; font-size: 11px;")
        row_otp.addWidget(self.lbl_otp_status)
        lay.addLayout(row_otp)

        lay.addWidget(self._sep())

        # Maintenance tools
        lay.addWidget(QLabel("Bakım:"))
        row2 = QHBoxLayout()
        self.btn_verify = QPushButton("USB Belleği Doğrula")
        self.btn_verify.setToolTip(
            "Seçili USB belleğin ETAP 3.0 sunucusunda kayıtlı olup olmadığını kontrol eder"
        )
        self.btn_verify.clicked.connect(self.do_verify)
        self.btn_clean_flash = QPushButton("USB Virüs Temizle")
        self.btn_clean_flash.clicked.connect(self.do_clean_flash)
        self.btn_clean_pc = QPushButton("Bilgisayarı Temizle")
        self.btn_clean_pc.clicked.connect(self.do_clean_pc)
        row2.addWidget(self.btn_verify)
        row2.addWidget(self.btn_clean_flash)
        row2.addWidget(self.btn_clean_pc)
        lay.addLayout(row2)

        self.out = QTextEdit()
        self.out.setReadOnly(True)
        lay.addWidget(self.out, 1)
        return pg

    def _build_usb_empty_card(self):
        card = QFrame()
        card.setObjectName("emptyCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 22, 20, 22)
        lay.setSpacing(8)

        self.lbl_empty_icon = QLabel("🔌")
        f_ico = QFont()
        f_ico.setPointSize(28)
        self.lbl_empty_icon.setFont(f_ico)
        self.lbl_empty_icon.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_empty_icon)

        self.lbl_empty_title = QLabel("USB Bellek Takın")
        self.lbl_empty_title.setObjectName("emptyTitle")
        self.lbl_empty_title.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_empty_title)

        self.lbl_empty_desc = QLabel("Bellek takıldığında otomatik olarak algılanır.")
        self.lbl_empty_desc.setAlignment(Qt.AlignCenter)
        self.lbl_empty_desc.setWordWrap(True)
        lay.addWidget(self.lbl_empty_desc)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.btn_empty_refresh = QPushButton("🔄 Yenile")
        self.btn_empty_refresh.setObjectName("btnSecondary")
        self.btn_empty_refresh.clicked.connect(self.refresh_usb)
        btn_row.addWidget(self.btn_empty_refresh)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)
        return card

    def _build_usb_main_card(self):
        card = QFrame()
        card.setObjectName("usbCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        # Device selector + refresh
        sel_row = QHBoxLayout()
        self.cmb = QComboBox()
        self.cmb.currentIndexChanged.connect(self.on_device_changed)
        sel_row.addWidget(self.cmb, 1)

        self.btn_refresh = QPushButton("🔄 Yenile")
        self.btn_refresh.setObjectName("btnSecondary")
        self.btn_refresh.setToolTip("Takılı USB bellekleri yeniden tara")
        self.btn_refresh.clicked.connect(self.refresh_usb)
        sel_row.addWidget(self.btn_refresh)
        lay.addLayout(sel_row)

        # Details grid (mirrors eta-usb-register 3.0.1 MainWindow.glade)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)

        def _make_key(text):
            lbl = QLabel(text)
            lbl.setObjectName("keyLabel")
            return lbl

        def _make_val(text="—", mono=False):
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            if mono:
                lbl.setObjectName("monoValue")
            return lbl

        self.lbl_brand_name = _make_val("—")
        self.lbl_capacity = _make_val("—")
        self.lbl_serial = _make_val("—")
        self.lbl_uuid = _make_val("Bulunamadı", mono=True)

        form.addRow(_make_key("Marka / Ad"), self.lbl_brand_name)
        form.addRow(_make_key("Kapasite"), self.lbl_capacity)
        form.addRow(_make_key("Seri No"), self.lbl_serial)
        form.addRow(_make_key("UUID"), self.lbl_uuid)
        lay.addLayout(form)

        # Status line
        self.lbl_usb_status = QLabel("")
        self.lbl_usb_status.setWordWrap(True)
        self.lbl_usb_status.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay.addWidget(self.lbl_usb_status)

        # Action buttons (Copy link + Pair with EBA)
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        self.btn_copy_link = QPushButton("📋 Kopyala")
        self.btn_copy_link.setObjectName("btnSecondary")
        self.btn_copy_link.setToolTip("Kayıt bağlantısını kopyala")
        self.btn_copy_link.setEnabled(False)
        self.btn_copy_link.clicked.connect(self.on_copy_clicked)
        act_row.addWidget(self.btn_copy_link)

        self.btn_register = QPushButton("🔗 EBA ile Eşleştir")
        self.btn_register.setObjectName("btnPrimary")
        self.btn_register.setEnabled(False)
        self.btn_register.clicked.connect(self.on_register_clicked)
        act_row.addWidget(self.btn_register, 1)
        lay.addLayout(act_row)

        return card

    def _build_spinner_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.addStretch(1)
        lbl = self._title("Lütfen Bekleyiniz...")
        lay.addWidget(lbl)
        self.lbl_status = QLabel("")
        self.lbl_status.setAlignment(Qt.AlignCenter)
        self.lbl_status.setWordWrap(True)
        lay.addWidget(self.lbl_status)
        bar = QProgressBar(pg)
        bar.setRange(0, 0)
        bar.setTextVisible(False)
        lay.addWidget(bar)
        lay.addStretch(1)
        return pg

    def _build_otp_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)

        top = QHBoxLayout()
        self.btn_otp_back = QPushButton("Geri Dön")
        self.btn_otp_back.clicked.connect(lambda: self.show_start())
        top.addWidget(self.btn_otp_back)
        t = self._title("Okul Tahtalarına OTP (PIN) Tanımla")
        top.addWidget(t, 1)
        lay.addLayout(top)
        lay.addWidget(self._sep())

        info_card = QLabel(
            "• Akıllı tahtalarda USB belleğe ihtiyaç duymadan, telefonunuzdaki dinamik "
            "<b>30 saniyelik OTP (PIN) kodu</b> ile oturum açabilirsiniz.<br>"
            "• Bu anahtar yerel ağdaki <b>Sungur Sunucusu</b> aracılığıyla okuldaki tüm tahtaların "
            "<code>/etc/otp-secrets.json</code> dosyasına güvenle dağıtılır."
        )
        info_card.setWordWrap(True)
        lay.addWidget(info_card)

        form = QFormLayout()
        self.lbl_otp_teacher_info = QLabel("-")
        form.addRow("Öğretmen:", self.lbl_otp_teacher_info)

        row_sec = QHBoxLayout()
        self.lbl_otp_secret_val = QLabel("----------------")
        f_sec = QFont("Courier")
        f_sec.setBold(True)
        f_sec.setPointSize(12)
        self.lbl_otp_secret_val.setFont(f_sec)
        self.lbl_otp_secret_val.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row_sec.addWidget(self.lbl_otp_secret_val)

        self.btn_otp_regen = QPushButton("Yeni Anahtar")
        self.btn_otp_regen.clicked.connect(self.regen_otp_secret)
        row_sec.addWidget(self.btn_otp_regen)

        self.btn_otp_copy = QPushButton("Kopyala")
        self.btn_otp_copy.clicked.connect(self.copy_otp_secret)
        row_sec.addWidget(self.btn_otp_copy)
        row_sec.addStretch(1)

        form.addRow("Dinamik OTP Anahtarı:", row_sec)
        lay.addLayout(form)

        mid_row = QHBoxLayout()
        self.lbl_otp_qr = QLabel()
        self.lbl_otp_qr.setFixedSize(160, 160)
        self.lbl_otp_qr.setAlignment(Qt.AlignCenter)
        self.lbl_otp_qr.setStyleSheet("background-color: #ffffff; border: 1px solid #ccc;")
        mid_row.addWidget(self.lbl_otp_qr)

        qr_info = QLabel(
            "<b>Telefon Kurulumu:</b><br><br>"
            "1. Telefonunuzdan <b>Google Authenticator</b>, <b>FreeOTP</b> veya "
            "herhangi bir TOTP uygulamasını açın.<br>"
            "2. <b>+</b> simgesine basıp yandaki QR kodu kamerayla taratın.<br>"
            "3. Uygulamanızda 30 saniyede bir değişen 6 haneli kod üretilecektir."
        )
        qr_info.setWordWrap(True)
        mid_row.addWidget(qr_info, 1)
        lay.addLayout(mid_row)
        lay.addWidget(self._sep())

        form_sungur = QFormLayout()
        row_srv = QHBoxLayout()
        self.ed_sungur_url = QLineEdit()
        self.ed_sungur_url.setPlaceholderText("http://etap-sungur.local:8080")
        row_srv.addWidget(self.ed_sungur_url, 1)

        self.btn_sungur_test = QPushButton("🔌 Bağlantıyı Test Et")
        self.btn_sungur_test.clicked.connect(self.test_sungur_connection)
        row_srv.addWidget(self.btn_sungur_test)
        form_sungur.addRow("Sungur Sunucu:", row_srv)

        self.ed_sungur_token = QLineEdit()
        self.ed_sungur_token.setEchoMode(QLineEdit.Password)
        self.ed_sungur_token.setPlaceholderText("Sungur X-Admin-Token")
        form_sungur.addRow("Yönetici Parolası:", self.ed_sungur_token)
        lay.addLayout(form_sungur)

        self.lbl_sungur_status = QLabel("")
        self.lbl_sungur_status.setWordWrap(True)
        lay.addWidget(self.lbl_sungur_status)

        row_act = QHBoxLayout()
        self.btn_otp_dry_run = QPushButton("🔍 Tahtaları Test Et (Dry-Run)")
        self.btn_otp_dry_run.setToolTip(
            "Tahtalara yazmadan bağlantı ve kullanıcı durumunu kontrol eder."
        )
        self.btn_otp_dry_run.clicked.connect(lambda: self.deploy_otp(dry_run=True))

        self.btn_otp_deploy = QPushButton("🚀 Okuldaki Tüm Tahtalara Dağıt")
        self.btn_otp_deploy.setStyleSheet(
            "font-weight: bold; background-color: #2E7D32; color: white; padding: 6px;"
        )
        self.btn_otp_deploy.clicked.connect(lambda: self.deploy_otp(dry_run=False))

        row_act.addWidget(self.btn_otp_dry_run)
        row_act.addWidget(self.btn_otp_deploy)
        lay.addLayout(row_act)

        self.txt_otp_report = QTextEdit()
        self.txt_otp_report.setReadOnly(True)
        self.txt_otp_report.setMaximumHeight(120)
        lay.addWidget(self.txt_otp_report)

        return pg

    # --- Helpers ---

    def set_spinner_status(self, text):
        try:
            self.lbl_status.setText(text)
        except Exception:
            pass

    def log(self, text):
        self.out.append(text)

    def _busy(self):
        return self._worker is not None and self._worker.isRunning()

    def _run_bg(self, fn, slot, *args, **kwargs):
        if self._busy():
            return False
        w = Worker(fn, *args, **kwargs)
        self._worker = w
        w.done.connect(slot)
        w.finished.connect(w.deleteLater)
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
        except Exception:
            pass
        w.start()
        return True

    def _bg_done(self):
        try:
            QApplication.restoreOverrideCursor()
        except Exception:
            pass
        self._worker = None

    def _show_report(self, rows):
        colors = theme_manager.get_status_colors(self._theme_is_dark)
        parts = []
        for kind, text in rows:
            c = colors.get(kind, colors["head"])
            bold = "font-weight:bold;" if kind in ("ok", "err", "head") else ""
            parts.append(
                f'<div style="color:{c};{bold}">{html.escape(str(text))}</div>'
            )
        try:
            self.out.setHtml("".join(parts))
        except Exception:
            self.out.setPlainText("\n".join(t for _, t in rows))

    def ask(self, title, text):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Question)
        btn_ok = box.addButton("Tamam", QMessageBox.AcceptRole)
        box.addButton("İptal", QMessageBox.RejectRole)
        box.setDefaultButton(btn_ok)
        box.exec()
        return box.clickedButton() == btn_ok

    def ask_yes_no(self, title, text, default_yes=True):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setIcon(QMessageBox.Question)
        btn_yes = box.addButton("Evet", QMessageBox.YesRole)
        btn_no = box.addButton("Hayır", QMessageBox.NoRole)
        box.setDefaultButton(btn_yes if default_yes else btn_no)
        box.exec()
        return box.clickedButton() == btn_yes

    def info(self, title, msg, action="", detail=""):
        full = msg + (f"\n\nNe yapmalıyım: {action}" if action else "")
        if detail:
            full += f"\n\nDetay: {detail}"
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(full)
        box.setIcon(QMessageBox.Information)
        btn_ok = box.addButton("Tamam", QMessageBox.AcceptRole)
        box.setDefaultButton(btn_ok)
        box.exec()

    def show_about(self):
        box = QMessageBox(self)
        box.setWindowTitle("Hakkında")
        box.setText(
            f"ETA USB Kayıt (Windows) v{APP_VERSION}\n\n"
            f"Pardus eta-usb-register {UPSTREAM_REGISTER_VERSION} / "
            f"eta-usb-login {UPSTREAM_LOGIN_VERSION} Windows uyarlaması (GPL-3.0+).\n"
            "ETAP akıllı tahtalarında USB belleğinizi EBA hesabıyla eşleştirin.\n\n"
            "Orijinal Pardus uygulamasından Selçuklu MTAL "
            "Bilişim Teknolojileri Alanı tarafından uyarlanmıştır."
        )
        pix = QPixmap(app_asset("logo.png"))
        if not pix.isNull():
            box.setIconPixmap(
                pix.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        btn_ok = box.addButton("Tamam", QMessageBox.AcceptRole)
        box.setDefaultButton(btn_ok)
        box.exec()

    def show_sungur_settings(self):
        dlg = SungurSettingsDialog(self, self.settings)
        if dlg.exec() == QDialog.Accepted:
            self.check_sungur_availability()
            if hasattr(self, "ed_sungur_url") and hasattr(self, "ed_sungur_token"):
                self.ed_sungur_url.setText(
                    self.settings.value("sungur_url", sungur_client.DEFAULT_SUNGUR_URL)
                )
                raw_tok = self.settings.value("sungur_token", "")
                self.ed_sungur_token.setText(dpapi_win.unprotect_secret(raw_tok))

    def show_start(self):
        self.stack.setCurrentIndex(PAGE_START)
        self.check_sungur_availability()
        self._check_leftover_credentials()

    def _check_leftover_credentials(self):
        """Prompt user to delete orphaned legacy ~/1.credentials files if present."""
        if getattr(self, "_credentials_cleanup_prompted", False):
            return
        home_fb = os.path.join(os.path.expanduser("~"), "1.credentials")
        if os.path.exists(home_fb):
            self._credentials_cleanup_prompted = True
            if self.ask_yes_no(
                "Geçici Dosya Temizliği",
                "Ev dizininde ('~/1.credentials') eski sürümden kalma geçici kimlik dosyası bulundu.\n\n"
                "Yeni ETAP 3.0 sisteminde bu dosya kullanılmaz ve ortak bilgisayarlarda güvenlik riski oluşturabilir.\n\n"
                "Bu geçici dosya silinsin mi?",
            ):
                try:
                    os.remove(home_fb)
                    self.log("Ev dizinindeki eski '1.credentials' dosyası temizlendi.")
                except Exception as exc:
                    self.log(f"1.credentials silinemedi: {exc}")

    # --- ETAP 3.0 USB Detection & Pairing ---

    @staticmethod
    def _usb_key(d):
        d = d or {}
        return (
            d.get("mountpoint") or "",
            d.get("uuid") or "",
            d.get("serial") or "",
            d.get("error") or "",
        )

    @staticmethod
    def _usb_display_text(d):
        name = d.get("name") or d.get("label") or "USB Bellek"
        cap = usb_manager_win.format_size_bytes(d.get("size_bytes", 0))
        mp = d.get("mountpoint") or d.get("device") or ""
        return f"{name} [ {cap} ] ( {mp} )"

    def _apply_empty_state_style(self):
        if not hasattr(self, "lbl_empty_desc"):
            return
        c = theme_manager.get_status_colors(self._theme_is_dark)
        if self._last_usb_error:
            self.lbl_empty_desc.setStyleSheet(f"color: {c['err']}; font-weight: bold;")
        else:
            self.lbl_empty_desc.setStyleSheet(f"color: {c['muted']};")

    def _set_empty_state(self, error: str):
        self._last_usb_error = error or ""
        if error:
            self.lbl_empty_icon.setText("⚠️")
            self.lbl_empty_title.setText("USB bellek okunamadı")
            self.lbl_empty_desc.setText(error)
        else:
            self.lbl_empty_icon.setText("🔌")
            self.lbl_empty_title.setText("USB Bellek Takın")
            self.lbl_empty_desc.setText("Bellek takıldığında otomatik olarak algılanır.")
        self._apply_empty_state_style()

    def _set_usb_status(self, text: str, kind: str = "muted"):
        self._usb_status_kind = kind
        self.lbl_usb_status.setText(text)
        self._apply_usb_status_style()

    def _apply_usb_status_style(self):
        if not hasattr(self, "lbl_usb_status"):
            return
        c = theme_manager.get_status_colors(self._theme_is_dark)
        color = c.get(self._usb_status_kind, c["muted"])
        weight = "font-weight: bold;" if self._usb_status_kind in ("err", "ok") else ""
        self.lbl_usb_status.setStyleSheet(f"color: {color}; {weight}")

    def _set_pairing_buttons(self, valid: bool):
        self.btn_copy_link.setEnabled(valid)
        self.btn_register.setEnabled(valid and not self._opening_browser)

    def refresh_usb(self):
        keep = self._usb_key(self.current_device) if self.current_device else None
        self._last_usb_error = ""
        try:
            devs = usb_manager_win.list_usb_devices_win()
        except Exception as exc:
            devs = []
            self._last_usb_error = f"USB aygıtları okunamadı: {exc}"
        self._apply_devices(devs, keep_key=keep)

    def _apply_devices(self, devs: list[dict], keep_key=None):
        self.devices = list(devs or [])
        self.cmb.blockSignals(True)
        self.cmb.clear()
        for d in self.devices:
            self.cmb.addItem(self._usb_display_text(d))
        self.cmb.blockSignals(False)

        if not self.devices:
            self.current_device = None
            self.usb_stack.setCurrentIndex(0)
            self._clear_details()
            self._set_empty_state(self._last_usb_error)
            return

        idx = 0
        if keep_key:
            for j, d in enumerate(self.devices):
                if self._usb_key(d) == keep_key:
                    idx = j
                    break
        self.cmb.setCurrentIndex(idx)
        self.usb_stack.setCurrentIndex(1)
        self._refresh_details()

    def _auto_refresh_usb(self):
        """Auto-detect USB attach/detach while on the main screen without stealing focus."""
        try:
            if self._busy():
                return
            if self.stack.currentIndex() != PAGE_START:
                return
            if QApplication.activeModalWidget() is not None:
                return
            err = ""
            try:
                devs = usb_manager_win.list_usb_devices_win()
            except Exception as exc:
                devs = []
                err = f"USB aygıtları okunamadı: {exc}"
        except Exception:
            return

        try:
            old_sig = [self._usb_key(d) for d in (self.devices or [])]
            new_sig = [self._usb_key(d) for d in (devs or [])]
            if old_sig == new_sig and err == self._last_usb_error:
                return
            self._last_usb_error = err
            keep = self._usb_key(self.current_device) if self.current_device else None
            self._apply_devices(devs, keep_key=keep)
        except Exception:
            pass

    def on_device_changed(self, _index):
        self._refresh_details()

    def _clear_details(self):
        self.lbl_brand_name.setText("—")
        self.lbl_capacity.setText("—")
        self.lbl_serial.setText("—")
        self.lbl_serial.setToolTip("")
        self.lbl_uuid.setText("Bulunamadı")
        self._set_usb_status("", "muted")
        self._set_pairing_buttons(False)

    def _refresh_details(self):
        idx = self.cmb.currentIndex()
        dev = self.devices[idx] if 0 <= idx < len(self.devices) else None
        self.current_device = dev
        if dev is None:
            self._clear_details()
            return

        brand = (dev.get("brand") or "").strip()
        name = (dev.get("name") or "").strip()
        brand_parts = [v for v in (brand, name) if v]
        brand_name = " / ".join(brand_parts) if brand_parts else "—"
        self.lbl_brand_name.setText(brand_name)

        self.lbl_capacity.setText(
            usb_manager_win.format_size_bytes(dev.get("size_bytes", 0))
        )

        serial = (dev.get("serial") or "").strip()
        self.lbl_serial.setText(serial or "—")
        self.lbl_serial.setToolTip(serial or "")

        dev_uuid = (dev.get("uuid") or "").strip()
        self.lbl_uuid.setText(dev_uuid or "Bulunamadı")

        ok, _title, err_msg = usb_manager_win.preflight(dev)
        self._set_pairing_buttons(ok)
        if not ok:
            self._set_usb_status(err_msg, "err")
        else:
            part_style = str(dev.get("partition_style") or "").upper()
            if part_style == "RAW":
                self._set_usb_status(
                    "Uyarı: USB bellek bölümsüz (superfloppy) görünüyor; bazı tahtalarda algılanmayabilir. "
                    "Yine de eşleştirmek için 'EBA ile Eşleştir' düğmesine tıklayabilirsiniz.",
                    "warn",
                )
            else:
                self._set_usb_status(
                    "USB bellek hazır. Eşleştirmek için 'EBA ile Eşleştir' düğmesine tıklayın.",
                    "ok",
                )

    def _register_url_for_current(self) -> str | None:
        dev = self.current_device
        if dev is None:
            return None
        ok, _title, err_msg = usb_manager_win.preflight(dev)
        if not ok:
            self._set_usb_status(err_msg, "err")
            return None
        try:
            return usb_manager_win.build_register_url(
                self.base_url,
                dev["uuid"],
                usb_name=dev.get("name") or dev.get("label"),
                usb_size_bytes=dev.get("size_bytes"),
                usb_brand=dev.get("brand"),
                usb_serial=dev.get("serial"),
            )
        except ValueError as exc:
            self._set_usb_status(str(exc), "err")
            return None

    def on_copy_clicked(self):
        url = self._register_url_for_current()
        if not url:
            return
        try:
            QApplication.clipboard().setText(url)
        except Exception:
            return
        self._set_usb_status("Kayıt bağlantısı panoya kopyalandı.", "info")
        self.log("Kayıt bağlantısı panoya kopyalandı.")

    def on_register_clicked(self):
        """Open EBA pairing page in the system browser (guarded against double clicks)."""
        if self._opening_browser:
            return
        url = self._register_url_for_current()
        if not url:
            return

        self._opening_browser = True
        self._browser_device = dict(self.current_device or {})
        self.btn_register.setEnabled(False)
        self._set_usb_status("Kayıt sayfası tarayıcınızda açılıyor...", "info")

        w = Worker(_backend_open_browser, url)
        self._browser_worker = w
        w.done.connect(self._on_browser_opened)
        w.finished.connect(w.deleteLater)
        w.start()

    def _on_browser_opened(self, ok, opened):
        self._browser_worker = None
        opened_dev = self._browser_device
        self._browser_device = None
        self._opening_browser = False

        dev = self.current_device
        is_valid = bool(dev and usb_manager_win.preflight(dev)[0])
        self.btn_register.setEnabled(is_valid)

        same_device = (
            dev is not None
            and opened_dev is not None
            and dev.get("mountpoint") == opened_dev.get("mountpoint")
            and dev.get("uuid") == opened_dev.get("uuid")
        )
        if not same_device:
            return

        if ok and opened:
            self._set_usb_status(
                "Kayıt sayfası tarayıcıda açıldı. Eşleştirmeyi EBA hesabınızla tamamlayabilirsiniz.",
                "ok",
            )
            self.log(
                f"EBA eşleştirme sayfası tarayıcıda açıldı (UUID: {dev.get('uuid')})."
            )
        else:
            self._set_usb_status(
                "Tarayıcı açılamadı. Kopyalama düğmesiyle bağlantıyı tarayıcınıza yapıştırabilirsiniz.",
                "err",
            )

    def on_manage_usb_clicked(self):
        """Open the EBA USB Register portal directly to view or remove paired USBs."""
        if self._opening_browser:
            return
        try:
            usb_manager_win.build_register_url(
                self.base_url, "00000000-0000-0000-0000-000000000000"
            )
        except ValueError as exc:
            self.info("Kayıt adresi geçersiz", str(exc))
            return

        self._opening_browser = True
        self.btn_manage_usb.setEnabled(False)
        w = Worker(_backend_open_browser, self.base_url)
        self._browser_worker = w
        w.done.connect(self._on_manage_browser_opened)
        w.finished.connect(w.deleteLater)
        w.start()

    def _on_manage_browser_opened(self, ok, opened):
        self._browser_worker = None
        self._opening_browser = False
        self.btn_manage_usb.setEnabled(True)
        dev = self.current_device
        if dev is not None:
            self.btn_register.setEnabled(bool(usb_manager_win.preflight(dev)[0]))
        if ok and opened:
            self.log(f"Kayıtlı USB yönetim sayfası açıldı: {self.base_url}")
        else:
            self.info(
                "Tarayıcı açılamadı",
                f"Lütfen tarayıcınızda şu adresi açın:\n\n{self.base_url}",
            )

    # --- Sungur availability & OTP flow ---

    def check_sungur_availability(self):
        if self._sungur_probe_worker is not None and self._sungur_probe_worker.isRunning():
            return
        if self.stack.currentIndex() != PAGE_START:
            return

        saved_url = self.settings.value("sungur_url", sungur_client.DEFAULT_SUNGUR_URL)
        w = Worker(sungur_client.is_sungur_online, saved_url)
        self._sungur_probe_worker = w
        w.done.connect(self._on_sungur_availability_done)
        w.finished.connect(w.deleteLater)
        w.start()

    def _on_sungur_availability_done(self, ok, is_online):
        self._sungur_probe_worker = None
        c = theme_manager.get_status_colors(self._theme_is_dark)
        if ok and is_online:
            self.btn_otp.setEnabled(True)
            self.btn_otp.setToolTip(
                "Sungur sunucusu aktif. Okul tahtalarına dinamik OTP tanımlayabilirsiniz."
            )
            self.lbl_otp_status.setStyleSheet(
                f"color: {c['ok']}; font-size: 11px; font-weight: bold;"
            )
            self.lbl_otp_status.setText("● Okul ağı aktif — Sungur sunucusuna bağlandı")
        else:
            self.btn_otp.setEnabled(False)
            self.btn_otp.setToolTip(
                "Okul yerel ağında Sungur sunucusuna ulaşılamadı.\n"
                "Tahtalara OTP tanımlamak için okulun yerel ağına bağlı olmalısınız."
            )
            self.lbl_otp_status.setStyleSheet(f"color: {c['muted']}; font-size: 11px;")
            self.lbl_otp_status.setText(
                "○ Sungur bulunamadı (Bu özellik yalnızca okul yerel ağında kullanılabilir)"
            )

    def on_btn_otp_clicked(self):
        self.open_eba_login()

    def open_eba_login(self):
        dlg = EbaLoginDialog(self)
        dlg.login_done.connect(self._on_token)
        if dlg.exec() == QDialog.Accepted and dlg.token:
            return
        if not self.token:
            self.show_start()

    def _on_token(self, token, info_url):
        self.token = token
        self.set_spinner_status("EBA öğretmen bilgileri doğrulanıyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(_backend_teacher_info, self._on_teacher_done, info_url)

    def _on_teacher_done(self, ok, payload):
        self._bg_done()
        if not ok:
            self.info(
                "Bağlantı hatası",
                "EBA'ya ulaşılamadı.",
                "İnterneti, tarih-saati ve güvenlik duvarını kontrol edip tekrar deneyin.",
                detail=str(payload),
            )
            self.token = ""
            self.show_start()
            return
        ok2, data = payload
        if not ok2:
            self.info(
                data["title"],
                data["message"],
                data.get("action", ""),
                data.get("detail", ""),
            )
            self.token = ""
            self.show_start()
            return
        self.teacher = data
        self.log(f"EBA girişi (OTP Modu): {data['name']} ({data['username']})")
        self.setup_otp_page()
        self.stack.setCurrentIndex(PAGE_OTP)

    # --- Maintenance tools (Verify, Clean Flash, Clean PC) ---

    def pick_tool_device(self):
        devs = usb_manager_win.list_usb_devices_win()
        if not devs:
            self.info("USB bulunamadı", "USB belleği takıp tekrar deneyin.")
            return None
        if len(devs) == 1:
            return devs[0]
        items = [self._usb_display_text(d) for d in devs]
        dlg = QInputDialog(self)
        dlg.setWindowTitle("USB seçin")
        dlg.setLabelText("USB:")
        dlg.setComboBoxItems(items)
        dlg.setOkButtonText("Tamam")
        dlg.setCancelButtonText("İptal")
        if self.current_device:
            cur_text = self._usb_display_text(self.current_device)
            if cur_text in items:
                dlg.setTextValue(cur_text)
        if dlg.exec() != QDialog.Accepted:
            return None
        item = dlg.textValue()
        if not item or item not in items:
            return None
        return devs[items.index(item)]

    def do_verify(self):
        dev = self.pick_tool_device()
        if not dev:
            return
        self.set_spinner_status("USB bellek ETAP 3.0 sunucusunda doğrulanıyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(_backend_verify, self._on_verify_done, dict(dev))

    def _on_verify_done(self, ok, payload):
        self._bg_done()
        self.show_start()
        if not ok:
            self.info(
                "Bağlantı hatası",
                "Doğrulama yapılamadı.",
                "Tekrar deneyin.",
                detail=str(payload),
            )
            return
        res = payload
        o = res.get("owner")
        rows = []
        if o:
            owner_line = f"Sahip: {o['name']}"
            if o.get("role"):
                owner_line += f" ({o['role']})"
            rows.append(("head", owner_line))
            if o.get("institution"):
                rows.append(("head", f"Kurum: {o['institution']}"))
            rows.append(
                (
                    "head",
                    f"UUID: {o.get('usb_uuid', '-')} | Seri: {o.get('usb_serial', '-')} | EBA ID: {o.get('eba_id_masked', '-')}",
                )
            )
        for name, good, msg in res["checks"]:
            if good in ("skipped", "warn"):
                rows.append(("warn", f"⚠️ {name}: {msg}"))
            elif good:
                rows.append(("ok", f"✓ {name}: {msg}"))
            else:
                rows.append(("err", f"✗ {name}: {msg}"))

        if res["ok"]:
            server_chk = next((c for c in res["checks"] if c[0] == "EBA kaydı"), None)
            if server_chk and server_chk[1] == "skipped":
                rows.append(
                    (
                        "warn",
                        "Sonuç: USB bilgileri geçerli ancak internet olmadığı için EBA kaydı doğrulanamadı.",
                    )
                )
            else:
                rows.append(("ok", "Sonuç: Bu USB bellek ETAP 3.0 tahtalarında çalışır."))
        else:
            rows.append(
                (
                    "err",
                    "Sonuç: Bu USB bellek TAHTADA ÇALIŞMAZ — yukarıdaki ✗ satırına bakın.",
                )
            )

        rows.append(("info", "Not: USB'yi tahtada giriş ekranındayken takın."))
        self._show_report(rows)

    def do_clean_flash(self):
        dev = self.pick_tool_device()
        if not dev:
            return
        mp = dev.get("mountpoint") or ""
        self.set_spinner_status("Virüs ve sahte kısayollar taranıyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(
            _backend_scan_flash,
            self._on_flash_scan_done,
            mp,
            dev.get("label") or "",
        )

    def _on_flash_scan_done(self, ok, payload):
        self._bg_done()
        self.show_start()
        if not ok:
            self.info("Tarama hatası", "Tarama yapılamadı.", detail=str(payload))
            return
        scan = payload
        if scan["error"]:
            self.info("Tarama hatası", scan["error"])
            return
        n_bad = (
            len(scan["bad_exes"])
            + len(scan["shortcut_hits"])
            + len(scan["orphan_lnks"])
            + (1 if scan["autorun"] else 0)
            + len(scan.get("folder_clones", []))
            + len(scan.get("sub_lnks", []))
            + len(scan.get("sub_infs", []))
        )
        detail = []
        if scan["autorun"]:
            detail.append("• autorun.inf")
        detail += [f"• {b}" for b in scan["bad_exes"]]
        detail += [
            f"• {c} (klasör taklidi .exe, silinecek)"
            for c in scan.get("folder_clones", [])
        ]
        detail += [
            f"• {h['lnk']} (→ {h['folder']} klasörünün sahte kısayolu)"
            for h in scan["shortcut_hits"]
        ]
        detail += [f"• {l} (sahipsiz kısayol, silinecek)" for l in scan["orphan_lnks"]]
        detail += [
            f"• {l} (alt klasör kısayolu, silinecek)"
            for l in scan.get("sub_lnks", [])
        ]
        detail += [
            f"• {l} (alt klasör inf, silinecek)" for l in scan.get("sub_infs", [])
        ]
        detail += [f"• gizli: {h}" for h in scan["hidden"]]
        for st in scan["stash"]:
            inside = ", ".join(st["items"][:5]) + ("…" if len(st["items"]) > 5 else "")
            kind = "sürücü etiketli" if st.get("why") == "etiket" else "isimsiz"
            detail.append(
                f"• '{st['folder']}' ({kind} zulalama) içine taşınmış {len(st['items'])} öğe ({inside}) → köke iade edilecek"
            )
        if scan["orphan_lnks"] or scan["suspicious"]:
            if scan["suspicious"]:
                detail.append(
                    f"• bilinmeyen .exe — silinmeyecek, elle bakın: {', '.join(scan['suspicious'])}"
                )
        if n_bad == 0 and not scan["hidden"] and not scan["stash"]:
            self.info("Temiz", "USB'de bilinen virüs izi yok.")
            return
        if not self.ask(
            "Virüs temizlensin mi?",
            f"{n_bad} zararlı öğe bulundu:\n"
            + "\n".join(detail)
            + "\n\nBunlar silinip gizlenenler geri açılacak, zulalama klasöründekiler köke iade edilecek.",
        ):
            return
        self.set_spinner_status("Bulunan zararlılar temizleniyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(
            _backend_clean_flash,
            self._on_flash_clean_done,
            scan.get("root") or "",
            scan.get("label") or "",
        )

    def _on_flash_clean_done(self, ok, payload):
        self._bg_done()
        self.show_start()
        if not ok:
            self.info("Temizlik hatası", "Temizlik yapılamadı.", detail=str(payload))
            return
        rep = payload
        rows = [
            (
                ("ok", f"Silindi: {', '.join(rep['removed'])}")
                if rep["removed"]
                else ("info", "Silinen: yok")
            )
        ]
        if rep["unhidden"]:
            rows.append(("ok", f"Geri açıldı: {', '.join(rep['unhidden'])}"))
        if rep["restored_items"]:
            rows.append(("ok", "Köke iade edildi:"))
            rows += [("ok", f"  • {m}") for m in rep["restored_items"]]
        if rep["restored"]:
            rows.append(("ok", rep["restored"]))
        if rep["kept"]:
            rows.append(("warn", f"Ellemedim (elle bakın): {', '.join(rep['kept'])}"))
        if rep["errors"]:
            rows.append(("err", "Hatalar: " + "; ".join(rep["errors"])))
        rows.append(
            ("info", "Sonraki adım: USB Belleği Doğrula'ya basıp kaydı kontrol edin.")
        )
        self._show_report(rows)

    def do_clean_pc(self):
        self.set_spinner_status("Bilgisayar taranıyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(_backend_scan_pc, self._on_pc_scan_done)

    def _on_pc_scan_done(self, ok, payload):
        self._bg_done()
        self.show_start()
        if not ok:
            self.info("Desteklenmiyor", "Tarama yapılamadı.", detail=str(payload))
            return
        scan = payload
        if not scan.get("supported"):
            self.info(
                "Desteklenmiyor",
                scan.get("note", "PC temizliği yalnızca Windows'ta çalışır."),
            )
            return
        items = (
            [f"Başlangıç: {s['lnk']} → {s['target']}" for s in scan["startup"]]
            + [f"Başlangıç dosyası: {f}" for f in scan.get("startup_files", [])]
            + [f"Geçici: {f}" for f in scan.get("temp", [])]
            + [f"Otomatik başlatma: {r['name']} → {r['value']}" for r in scan["run"]]
            + [
                f"Kilitli: {p} (Görev Yöneticisi/Kayıt Defteri kilidi kaldırılacak)"
                for p in scan.get("policies", [])
            ]
            + [
                f"Çalışan zararlı: {p['name']} (sonlandırılacak)"
                for p in scan.get("processes", [])
            ]
            + [
                f"MAKİNE GENELİ (yönetici modunda silinir): {r['name']} → {r['value']}"
                for r in scan.get("run_machine", [])
            ]
            + [
                f"MAKİNE GENELİ (yönetici modunda silinir): {f}"
                for f in scan.get("startup_machine", [])
            ]
        )
        if not items:
            self.info(
                "Temiz",
                "Bilgisayarda bilinen virüs izi yok.\nNot: tam güvence için Windows Defender ile Tam Tarama önerilir.",
            )
            return

        has_machine = bool(scan.get("run_machine") or scan.get("startup_machine"))
        if has_machine and not virus_cleaner.is_admin():
            if self.ask_yes_no(
                "Yönetici İzni Gerekli",
                "Makine-geneli (HKLM veya Ortak Başlangıç) virüs kalıntıları tespit edildi.\n\n"
                "Bunların temizlenebilmesi için Yönetici (UAC) yetkisi gerekmektedir.\n\n"
                "Uygulama Yönetici Olarak yeniden başlatılsın mı?",
            ):
                virus_cleaner.ensure_admin()
                return

        if not self.ask(
            "Bunlar kaldırılsın mı?", "Şüpheli kayıtlar:\n" + "\n".join(items)
        ):
            return
        self.set_spinner_status("Bulunan zararlılar kaldırılıyor...")
        self.stack.setCurrentIndex(PAGE_SPINNER)
        self._run_bg(_backend_clean_pc, self._on_pc_clean_done, scan)

    def _on_pc_clean_done(self, ok, payload):
        self._bg_done()
        self.show_start()
        if not ok:
            self.info("Desteklenmiyor", "Temizlik yapılamadı.", detail=str(payload))
            return
        rep = payload
        rows = [
            (
                ("ok", f"Kaldırıldı: {', '.join(rep['removed'])}")
                if rep["removed"]
                else ("info", "Kaldırılan: yok")
            )
        ]
        if rep["errors"]:
            rows.append(("err", "Hatalar: " + "; ".join(rep["errors"])))
        rows.append(
            ("info", "Önemli: temizlikten sonra bilgisayarı yeniden başlatın.")
        )
        self._show_report(rows)

    # --- OTP & Sungur deployment methods ---

    def _clear_clipboard_if_matches(self, text):
        try:
            cb = QApplication.clipboard()
            if cb and cb.text() == text:
                cb.clear()
        except Exception:
            pass

    def setup_otp_page(self):
        if not self.teacher:
            return
        name = self.teacher.get("name", "")
        uname = self.teacher.get("username", "")
        ebaid = self.teacher.get("eba_id", "")
        self.lbl_otp_teacher_info.setText(
            f"<b>{html.escape(name)}</b> ({html.escape(uname)}) — EBA ID: {html.escape(str(ebaid))}"
        )

        saved_url = self.settings.value("sungur_url", sungur_client.DEFAULT_SUNGUR_URL)
        raw_token = self.settings.value("sungur_token", "")
        saved_token = dpapi_win.unprotect_secret(raw_token)
        self.ed_sungur_url.setText(saved_url)
        self.ed_sungur_token.setText(saved_token)
        self.lbl_sungur_status.setText("")
        self.txt_otp_report.clear()

        self.regen_otp_secret()

    def regen_otp_secret(self):
        self.otp_secret = otp_manager.generate_otp_secret()
        self.lbl_otp_secret_val.setText(self.otp_secret)
        self._update_otp_qr()

    def _update_otp_qr(self):
        if not self.teacher or not self.otp_secret:
            return
        uname = self.teacher.get("username", "kullanici")
        otp_url = otp_manager.get_otp_auth_url(username=uname, secret=self.otp_secret)
        pix, err = otp_manager.generate_qr_image(otp_url)
        if pix and not pix.isNull():
            self.lbl_otp_qr.setPixmap(
                pix.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        else:
            self.lbl_otp_qr.setText(f"QR Hatası:\n{err or 'Oluşturulamadı'}")

    def copy_otp_secret(self):
        sec = getattr(self, "otp_secret", "")
        if not sec:
            return
        try:
            QApplication.clipboard().setText(sec)
            QTimer.singleShot(30000, lambda t=sec: self._clear_clipboard_if_matches(t))
            self.btn_otp_copy.setText("Kopyalandı ✓ (30 sn)")
            QTimer.singleShot(1500, lambda: self.btn_otp_copy.setText("Kopyala"))
        except Exception:
            pass

    def test_sungur_connection(self):
        url = self.ed_sungur_url.text().strip() or sungur_client.DEFAULT_SUNGUR_URL
        token = self.ed_sungur_token.text().strip()
        self.settings.setValue("sungur_url", url)
        enc_token = dpapi_win.protect_secret(token)
        if enc_token is not None:
            self.settings.setValue("sungur_token", enc_token)
        self.settings.sync()

        c = theme_manager.get_status_colors(self._theme_is_dark)
        self.lbl_sungur_status.setStyleSheet(f"color: {c['info']};")
        self.lbl_sungur_status.setText("Sungur sunucusu test ediliyor...")
        self.btn_sungur_test.setEnabled(False)

        self._run_bg(_backend_test_sungur, self._on_sungur_test_done, url, token)

    def _on_sungur_test_done(self, ok, payload):
        self._bg_done()
        self.btn_sungur_test.setEnabled(True)
        c = theme_manager.get_status_colors(self._theme_is_dark)
        if not ok:
            self.lbl_sungur_status.setStyleSheet(
                f"color: {c['err']}; font-weight: bold;"
            )
            self.lbl_sungur_status.setText(f"Bağlantı Hatası: {payload}")
            return

        conn_ok, msg, _drift_data = payload
        if conn_ok:
            self.lbl_sungur_status.setStyleSheet(
                f"color: {c['ok']}; font-weight: bold;"
            )
            self.lbl_sungur_status.setText(f"✓ {msg}")
        else:
            self.lbl_sungur_status.setStyleSheet(
                f"color: {c['err']}; font-weight: bold;"
            )
            self.lbl_sungur_status.setText(f"✗ {msg}")

    def deploy_otp(self, dry_run=False):
        if not self.teacher or not self.teacher.get("eba_id"):
            self.info(
                "Hata", "EBA öğretmen bilgileri eksik. Lütfen tekrar giriş yapınız."
            )
            return

        url = self.ed_sungur_url.text().strip() or sungur_client.DEFAULT_SUNGUR_URL
        token = self.ed_sungur_token.text().strip()
        self.settings.setValue("sungur_url", url)
        enc_token = dpapi_win.protect_secret(token)
        if enc_token is not None:
            self.settings.setValue("sungur_token", enc_token)
        self.settings.sync()

        action_name = (
            "Tahtaları Test Etme (Dry-Run)"
            if dry_run
            else "Tüm Tahtalara OTP Dağıtımı"
        )
        warning = (
            "Okuldaki tüm akıllı tahtalar test edilecek ve kullanıcı durumları raporlanacaktır.\n\nDevam edilsin mi?"
            if dry_run
            else "Yeni OTP (PIN) anahtarınız okuldaki tüm akıllı tahtalara tanımlanacaktır.\n\n"
            "Telefonunuzdaki uygulamanın bu anahtarı taradığından emin misiniz?\n\nDevam edilsin mi?"
        )
        if not self.ask(action_name, warning):
            return

        ebaid = str(self.teacher.get("eba_id", ""))
        uname = self.teacher.get("username", "")
        fname = self.teacher.get("name", "")
        secret = self.otp_secret

        status_text = (
            "Sungur üzerinden tahtalar test ediliyor..."
            if dry_run
            else "Sungur üzerinden tahtalara OTP dağıtılıyor..."
        )
        self.set_spinner_status(status_text)
        self.stack.setCurrentIndex(PAGE_SPINNER)

        self._run_bg(
            _backend_deploy_otp,
            lambda ok, res: self._on_deploy_done(ok, res, dry_run),
            url,
            token,
            ebaid,
            uname,
            secret,
            fname,
            dry_run,
        )

    def _on_deploy_done(self, ok, payload, dry_run):
        self._bg_done()
        self.stack.setCurrentIndex(PAGE_OTP)

        if not ok:
            self.info(
                "Dağıtım Hatası", "Sungur ile iletişim kurulamadı.", detail=str(payload)
            )
            self.txt_otp_report.setPlainText(f"HATA: {payload}")
            return

        call_ok, msg, resp_data = payload
        if not call_ok:
            self.info("Başarısız", msg)
            self.txt_otp_report.setPlainText(f"BAŞARISIZ: {msg}")
            return

        data = resp_data or {}
        boards = data.get("boards", {})
        total = data.get("total", 0)
        successful = data.get("successful", 0)
        failed = data.get("failed", 0)

        lines = [
            f"{'TEST (DRY-RUN)' if dry_run else 'DAĞITIM'} RAPORU: {successful}/{total} tahta başarılı"
        ]
        lines.append("=" * 60)
        for b_name, b_info in sorted(boards.items()):
            if b_info.get("ok"):
                user_found = b_info.get("user", "")
                h = b_info.get("hash", "")[:8]
                lines.append(
                    f"✓ {b_name}: Başarılı (Kullanıcı: {user_found}, Hash: {h})"
                )
            else:
                err = b_info.get("error", "Bilinmeyen hata")
                lines.append(f"✗ {b_name}: {err}")

        self.txt_otp_report.setPlainText("\n".join(lines))

        if failed == 0 and total > 0:
            self.info(
                "İşlem Başarılı" if not dry_run else "Test Başarılı",
                f"Tüm tahtalar ({successful}/{total}) başarıyla tamamlandı.\n"
                f"{'Artık telefonunuzdaki OTP kodu ile tahtalara giriş yapabilirsiniz.' if not dry_run else 'Tüm tahtalar OTP dağıtımına hazır.'}",
            )
        else:
            self.info(
                "İşlem Tamamlandı (Kısmi Başarı)",
                f"{successful}/{total} tahta başarılı oldu. {failed} tahtada hata oluştu.\n"
                "Ayrıntılar için aşağıdaki rapor alanını inceleyiniz.",
            )


def run():
    try:
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except Exception:
        pass
    try:
        QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setWindowIcon(app_icon())

    # Validate REGISTER_URL before launching (mirrors upstream Main.py)
    base_url = usb_manager_win.get_register_base_url()
    try:
        usb_manager_win.build_register_url(
            base_url, "00000000-0000-0000-0000-000000000000"
        )
    except ValueError as exc:
        box = QMessageBox()
        box.setWindowTitle("Kayıt adresi geçersiz")
        box.setText(str(exc))
        box.setIcon(QMessageBox.Critical)
        box.addButton("Tamam", QMessageBox.AcceptRole)
        box.exec()
        sys.exit(2)

    # Load Turkish translation for standard Qt widgets/dialogs
    try:
        from PySide6.QtCore import QLibraryInfo, QTranslator

        tr_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        for qm_name in ("qtbase_tr", "qt_tr"):
            trans = QTranslator(app)
            if trans.load(qm_name, tr_dir):
                app.installTranslator(trans)
    except Exception:
        pass

    theme_manager.apply_theme(app)

    w = MainWindow(base_url=base_url)

    theme_manager.setup_theme_listener(
        app, lambda: theme_manager.apply_theme(app, w)
    )

    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
