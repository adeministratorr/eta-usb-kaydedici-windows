# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [v1.5] - 2026-10-05

### Added
- **System-Aware Theme Architecture (`src/theme_manager.py`):**
  - Automatic detection of Windows Dark Mode (`AppsUseLightTheme` registry check) and Qt ColorScheme (`Qt.ColorScheme.Dark`) with palette lightness fallback.
  - Dedicated standalone stylesheet assets: `assets/eta_dark.qss` and `assets/eta_light.qss`.
  - Scalable vector down-arrow icons for dropdowns: `assets/arrow_down_dark.svg` and `assets/arrow_down_light.svg`.
  - Dynamic runtime theme switching listener (`setup_theme_listener`) responding seamlessly to OS theme toggles.
- **Turkish Dialog Localization:**
  - Standard Qt Turkish translations (`qtbase_tr`, `qt_tr`) loaded on startup via `QTranslator`.
  - Replaced English confirmation buttons with explicit Turkish labels:
    - `ask()`: Uses "Tamam" and "İptal" instead of "OK" and "Cancel".
    - `ask_yes_no()`: Dedicated helper with "Evet" and "Hayır" buttons for file cleanup and UAC elevation prompts.
    - `info()` and `show_about()`: Explicit "Tamam" action buttons.
    - `pick_tool_device()` (`QInputDialog`): Localized with `setOkButtonText("Tamam")` and `setCancelButtonText("İptal")`.
    - `EbaLoginDialog`: Replaced generic `QDialogButtonBox.Close` with a clear "Kapat" button.
- **Unit Test Suite:**
  - Added `tests/test_theme.py` testing theme detection, WCAG contrast compliance, stylesheet color-pairing rules, and Turkish button localization.

### Fixed
- **Dark Mode Readability & Contrast Issues:**
  - Fixed unreadable white-on-white text in `QComboBox`, `QLineEdit`, and `QTextEdit` by guaranteeing `background-color` is always paired with explicit high-contrast `color` definitions.
  - Completely styled `QComboBox` drop-down popups (`QAbstractItemView`) with distinct background, text, hover, and selection states.
  - Replaced low-contrast hardcoded dark-gray texts (`#424242`, `#616161`, `#757575`) with WCAG 2.1 AA compliant palette colors.
  - Updated maintenance report headers (`_show_report`) to pure white (`#FFFFFF`) in dark mode to prevent black-on-dark invisible text.

---

## [v1.4] - 2026-10-02

### Fixed
- Fixed EBA login white screen on initial load race condition via `QTimer.singleShot` and automatic single retry mechanism.

---

## [v1.3] - 2026-10-02

### Added
- WebEngine packaging optimization with complete collection flags for `PySide6.QtWebEngineWidgets`, `PySide6.QtWebEngineCore`, and `PySide6.QtWebChannel`.
- Safe Chromium sandbox flags (`--no-sandbox`, `--disable-gpu`) for elevated Windows environments.
- Host-based SSL certificate verification matching MEB EBA endpoints.

---

## [v1.2] - 2026-10-01

### Added
- DPAPI encryption vault (`dpapi_win.py`) for protecting Sungur administrator secrets.
- `NoCache` isolated browser profile to prevent credential residue on shared classroom boards.
- Automatic clipboard cleanup timer for generated passwords.
- Safety warning and prompts for orphaned `1.credentials` files.
- On-demand UAC elevation for PC malware remediation.
- Synchronous discovery and deployment client for ETAP Sungur fleet management.

---

## [v1.1] - 2026-09-30

### Fixed
- PyInstaller build configuration: removed UPX compression to prevent DLL corruption; added explicit hidden imports for WebEngine and Pillow.

---

## [v1.0] - 2026-09-30

### Added
- Initial Windows port of Pardus `eta-usb-register` (v2.0.6).
- USB key validation, EBA account creation, and PC/USB virus cleanup tools.
