# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [v2.0.1] - 2026-12-23

### Fixed
- **External USB-NVMe / UASP Enclosure Detection (`src/usb_manager_win.py`):**
  - Fixed 64-bit Windows `HANDLE` argument marshaling (`CreateFileW` / `DeviceIoControl` / `CloseHandle` explicit `argtypes`/`restype`).
  - Added 5-layer external USB detection for `DRIVE_FIXED` drives (including Realtek RTL9210, JMicron JMS583, ASMedia ASM2362/ASM2464 UASP/USB-NVMe enclosures): `StorageDeviceProperty`, `StorageAdapterProperty` (`BusType == USB`), `PhysicalDriveN` fallback via `IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS`, `cfgmgr32.dll` PnP ancestor tree walk (`USB\` / `USBSTOR\` / `USB4\` / `UASP` / `THUNDERBOLT`), and Windows Storage WMI `MSFT_Disk` / `MSFT_Partition`.
  - Prioritized the USB bridge node's hardware `iSerial` (`USB\VID_...`) so USB-NVMe enclosures match Linux `eta-usb-login` sysfs serials.
  - Added `MSFT_Partition.Guid` fallback for NTFS GPT PARTUUID resolution and blocked invalid 32-bit `vol_serial_dw` fallback on NTFS.
  - Added explicit PyInstaller hidden imports for `win32api`, `win32file`, `win32com.client`, `pythoncom`, and `pywintypes` in `.github/workflows/build-windows.yml`.

---

## [v2.0] - 2026-12-23

### Changed (ETAP 3.0.1 / eta-usb-login 0.6.1 Parity)
- **New ETAP 3.0 Backend Architecture (`https://usb-register.eba.gov.tr/`):**
  - Migrated USB pairing flow from legacy ETAP 2.0.6 (`RegisterUsbUser` / `.credentials` file) to official Pardus `eta-usb-register 3.0.1`.
  - No `.credentials` file or password hash is written to or read from the USB drive anymore; all authentication and pairing happen securely in the user's browser on `https://usb-register.eba.gov.tr/`.
  - Supports `REGISTER_URL` environment variable override (matching upstream `eta-usb-register 3.0.1`).
- **Windows Hardware Metadata & UUID Extraction (`src/usb_manager_win.py`):**
  - Reads partition filesystem UUID (lowercase `xxxx-xxxx` for FAT/FAT32/exFAT) and automatically falls back to GPT `PartitionId` GUID or MBR `disksig-partnum` PARTUUID for NTFS drives — matching Linux `eta-usb-register 3.0.1` and `eta-usb-login 0.6.1`.
  - Extracts real hardware USB serial number (`iSerial`), brand, model, and byte capacity via `IOCTL_STORAGE_QUERY_PROPERTY` and WMI `Win32_DiskDrive` while filtering out Windows-synthesized port instance IDs.
  - Handles invalid UTF-8 / malformed Windows volume labels safely and displays unreadable USB errors directly in the interface instead of hiding the drive.
- **Redesigned Main Interface (`src/main_window.py`, `src/theme_manager.py`):**
  - Matches official `eta-usb-register 3.0.1` layout: automatic USB attach/detach detection, Brand/Name, Capacity, Serial No (`iSerial`), and monospace UUID display, **Kopyala** (Copy registration link), **EBA ile Eşleştir** (Pair with EBA with duplicate browser launch guard), and **Kayıtlı USB'lerim** portal shortcut.
  - Preserves all Windows-specific features: Sungur OTP (PIN) fleet deployment, USB & PC virus cleaning, system-aware Dark/Light theme, and Turkish dialog localization.
- **Board-Accurate USB Verification (`src/flash_verify.py`):**
  - Updated **USB Belleği Doğrula** to query `POST https://usb-register.eba.gov.tr/api/usb-login` (`uuid` + `usb_serial`), reproducing `eta-usb-login 0.6.1` checks (`registered`, `serial_mismatch`, `not_registered`, owner/institution display, and retry logic).

### Added
- Comprehensive ETAP 3.0 unit & offscreen UI test suite in `tests/test_usb_v3.py`.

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
