"""Tests for ETAP 3.0.1 USB pairing, Windows hardware metadata parsing, and /api/usb-login verification."""

import os
import struct
import sys
import uuid as uuid_lib
from urllib.parse import parse_qs, urlsplit

import pytest

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import flash_verify
import usb_manager_win


# --- UUID & URL helpers ---

@pytest.mark.parametrize(
    "raw,expected",
    [
        ("223C-F3F8", "223c-f3f8"),
        ("  223c-f3f8  ", "223c-f3f8"),
        ("12345678-01", "12345678-01"),
        (
            "A1B2C3D4-E5F6-4789-ABCD-0123456789EF",
            "a1b2c3d4-e5f6-4789-abcd-0123456789ef",
        ),
    ],
)
def test_normalize_uuid_valid(raw, expected):
    assert usb_manager_win.normalize_uuid(raw) == expected
    assert usb_manager_win.is_valid_uuid(raw) is True


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "01D9A2B3C4D5E6F7",  # 16-hex NTFS fs uuid without hyphen (rejected by upstream UUID_RE)
        "ZZZZ-1234",
        "not-a-uuid",
        "1234-5678-90",
    ],
)
def test_normalize_uuid_invalid(bad):
    assert usb_manager_win.is_valid_uuid(bad) is False
    with pytest.raises(ValueError):
        usb_manager_win.normalize_uuid(bad)


def test_build_register_url_params_and_override():
    url = usb_manager_win.build_register_url(
        "https://usb-register.eba.gov.tr/?foo=bar&uuid=old",
        "223C-F3F8",
        usb_name="ETAP USB",
        usb_size_bytes=31_000_000_000,
        usb_brand="SanDisk",
        usb_serial="4C530001230415112345",
    )
    parts = urlsplit(url)
    assert parts.scheme == "https"
    assert parts.netloc == "usb-register.eba.gov.tr"
    qs = parse_qs(parts.query)
    assert qs["foo"] == ["bar"]
    assert qs["uuid"] == ["223c-f3f8"]
    assert qs["usb_brand"] == ["SanDisk"]
    assert qs["usb_name"] == ["ETAP USB"]
    assert qs["usb_size"] == ["31000000000"]
    assert qs["usb_serial"] == ["4C530001230415112345"]


def test_build_register_url_rejects_bad_urls():
    with pytest.raises(ValueError):
        usb_manager_win.build_register_url("ftp://example.com/", "223c-f3f8")
    with pytest.raises(ValueError):
        usb_manager_win.build_register_url("https://user:pass@example.com/", "223c-f3f8")
    with pytest.raises(ValueError):
        usb_manager_win.build_register_url("https://usb-register.eba.gov.tr/", "invalid")


def test_usb_brand_resolution():
    assert usb_manager_win.usb_brand("SanDisk", "Ultra USB 3.0") == "SanDisk"
    assert usb_manager_win.usb_brand("Generic", "Kingston DataTraveler") == "Kingston"
    assert usb_manager_win.usb_brand("(Standard disk drives)", "Cruzer Blade") == "Cruzer"
    assert usb_manager_win.usb_brand("USB", "Transcend JetFlash") == "Transcend"
    assert usb_manager_win.usb_brand("", "") == ""


def test_format_size_bytes():
    assert usb_manager_win.format_size_bytes(0) == "—"
    assert usb_manager_win.format_size_bytes(512) == "512 B"
    assert usb_manager_win.format_size_bytes(32_000_000_000) == "32.0 GB"


# --- Windows binary struct & PnP parsers ---

def test_parse_storage_device_descriptor():
    header = bytearray(40)
    vendor = b"SanDisk\x00"
    model = b"Ultra Fit\x00"
    serial = b"4C530001230415112345\x00"

    vendor_off = len(header)
    model_off = vendor_off + len(vendor)
    serial_off = model_off + len(model)

    # Offsets at 12, 16, 20, 24, BusType=7 (USB) at 28
    struct.pack_into("<IIIII", header, 12, vendor_off, model_off, 0, serial_off, 7)
    buf = bytes(header) + vendor + model + serial

    parsed = usb_manager_win.parse_storage_device_descriptor(buf)
    assert parsed["bus_type"] == 7
    assert parsed["vendor"] == "SanDisk"
    assert parsed["model"] == "Ultra Fit"
    assert parsed["serial"] == "4C530001230415112345"


def test_parse_partition_info_ex_gpt_and_mbr():
    # GPT partition with known GUID
    expected_guid = uuid_lib.UUID("12345678-9abc-4def-8123-456789abcdef")
    gpt_buf = bytearray(144)
    struct.pack_into("<I", gpt_buf, 0, usb_manager_win.PARTITION_STYLE_GPT)
    struct.pack_into("<I", gpt_buf, 24, 1)  # PartitionNumber = 1
    gpt_buf[48:64] = expected_guid.bytes_le

    parsed_gpt = usb_manager_win.parse_partition_info_ex(bytes(gpt_buf))
    assert parsed_gpt["style"] == "GPT"
    assert parsed_gpt["partition_number"] == 1
    assert parsed_gpt["gpt_guid"] == str(expected_guid)

    # MBR partition
    mbr_buf = bytearray(64)
    struct.pack_into("<I", mbr_buf, 0, usb_manager_win.PARTITION_STYLE_MBR)
    struct.pack_into("<I", mbr_buf, 24, 1)
    parsed_mbr = usb_manager_win.parse_partition_info_ex(bytes(mbr_buf))
    assert parsed_mbr["style"] == "MBR"
    assert parsed_mbr["partition_number"] == 1
    assert usb_manager_win.format_mbr_partuuid(0xABCD1234, 1) == "abcd1234-01"


def test_extract_pnp_usb_serial():
    real_pnp = r"USBSTOR\DISK&VEN_SANDISK&PROD_ULTRA&REV_1.00\4C530001230415112345&0"
    assert usb_manager_win.extract_pnp_usb_serial(real_pnp) == "4C530001230415112345"

    # Synthesized port-based instance ID (drive has no iSerial) must be rejected
    fake_pnp = r"USBSTOR\DISK&VEN_GENERIC&PROD_FLASH&REV_8.07\6&1A2B3C4D&0&0"
    assert usb_manager_win.extract_pnp_usb_serial(fake_pnp) == ""


def test_resolve_partition_uuid_fat_vs_ntfs():
    # FAT32 prefers filesystem volume serial UUID
    fat_uuid = usb_manager_win._resolve_partition_uuid(
        "FAT32",
        0x223CF3F8,
        {"style": "MBR", "partition_number": 1, "gpt_guid": ""},
        {"signature": 0xDEADBEEF, "partition_number": 1},
    )
    assert fat_uuid == "223c-f3f8"

    # NTFS skips VolumeSerialNumber and uses GPT PARTUUID (matching Linux eta-usb-register/login)
    ntfs_gpt_uuid = usb_manager_win._resolve_partition_uuid(
        "NTFS",
        0x223CF3F8,
        {
            "style": "GPT",
            "partition_number": 1,
            "gpt_guid": "12345678-9abc-4def-8123-456789abcdef",
        },
        {},
    )
    assert ntfs_gpt_uuid == "12345678-9abc-4def-8123-456789abcdef"

    # NTFS on MBR falls back to MBR PARTUUID
    ntfs_mbr_uuid = usb_manager_win._resolve_partition_uuid(
        "NTFS",
        0x223CF3F8,
        {"style": "MBR", "partition_number": 1, "gpt_guid": ""},
        {"signature": 0x1A2B3C4D, "partition_number": 1},
    )
    assert ntfs_mbr_uuid == "1a2b3c4d-01"

    # NTFS without readable PARTUUID must NOT fall back to truncated 32-bit vol_serial_dw
    ntfs_no_partuuid = usb_manager_win._resolve_partition_uuid(
        "NTFS",
        0x223CF3F8,
        {"style": "RAW", "partition_number": 0, "gpt_guid": ""},
        {},
    )
    assert ntfs_no_partuuid == ""

    # NTFS GPT GUID provided via MSFT_Partition fallback
    ntfs_msft_guid = usb_manager_win._resolve_partition_uuid(
        "NTFS",
        0x223CF3F8,
        {"style": "", "partition_number": 0, "gpt_guid": ""},
        {"msft_part_guid": "12345678-9abc-4def-8123-456789abcdef"},
    )
    assert ntfs_msft_guid == "12345678-9abc-4def-8123-456789abcdef"


def test_usb_nvme_uasp_adapter_and_pnp_detection():
    """Verify external USB-NVMe / UASP enclosures are detected while internal NVMe is excluded."""
    # 1. StorageAdapterProperty BusType=7 (USB) at byte offset 24
    adp_buf = bytearray(32)
    adp_buf[24] = usb_manager_win.BUS_TYPE_USB
    assert usb_manager_win.parse_storage_adapter_descriptor(bytes(adp_buf)) == 7

    # 2. VOLUME_DISK_EXTENTS parsing (DiskNumber=2 at offset 8)
    ext_buf = struct.pack("<III", 1, 0, 2)
    assert usb_manager_win.parse_volume_disk_extents(ext_buf) == 2

    # 3. UASP USB-NVMe enclosure PnP ancestor chain (disk is SCSI\..., parent is USB\VID_...)
    uasp_chain = [
        r"SCSI\DISK&VEN_REALTEK&PROD_RTL9210B-CG\7&1234ABCD&0&000000",
        r"USB\VID_0BDA&PID_9210\0123456789AB",
        r"USB\ROOT_HUB30\4&11223344&0&0",
        r"PCI\VEN_8086&DEV_A36D\3&11583659&0&A0",
    ]
    is_usb, bridge_serial = usb_manager_win.parse_pnp_usb_chain(uasp_chain)
    assert is_usb is True
    assert bridge_serial == "0123456789AB"

    # 4. Internal PCIe NVMe ancestor chain must NOT match USB
    internal_chain = [
        r"SCSI\DISK&VEN_NVME&PROD_SAMSUNG_SSD_980\5&ABCD1234&0&000000",
        r"PCI\VEN_144D&DEV_A809\4&12345678&0&00E0",
        r"ACPI\PNP0A08\0",
        r"HTREE\ROOT\0",
    ]
    is_usb_int, serial_int = usb_manager_win.parse_pnp_usb_chain(internal_chain)
    assert is_usb_int is False
    assert serial_int == ""

    # 5. Decision helper: USB-NVMe fixed drive accepted, C: and internal NVMe rejected
    assert usb_manager_win._is_external_usb_fixed_drive(
        "E:", {"bus_type": 17, "adapter_bus_type": 7}, {"interface": "SCSI"}
    ) is True
    assert usb_manager_win._is_external_usb_fixed_drive(
        "E:", {"bus_type": 17, "adapter_bus_type": 17}, {"interface": "SCSI", "pnp_is_usb": True}
    ) is True
    assert usb_manager_win._is_external_usb_fixed_drive(
        "E:", {"bus_type": 17, "adapter_bus_type": 17}, {"interface": "SCSI", "msft_bus_type": 7}
    ) is True
    assert usb_manager_win._is_external_usb_fixed_drive(
        "D:", {"bus_type": 17, "adapter_bus_type": 17}, {"interface": "SCSI", "pnp_is_usb": False}
    ) is False
    assert usb_manager_win._is_external_usb_fixed_drive(
        "C:", {"bus_type": 7, "adapter_bus_type": 7}, {"interface": "USB"}
    ) is False
    assert usb_manager_win._is_external_usb_fixed_drive(
        "E:", {"bus_type": 7, "adapter_bus_type": 7}, {"interface": "USB", "is_boot": True}
    ) is False

    # 6. Bridge iSerial takes priority over internal NVMe serial (matching Linux sysfs)
    chosen = usb_manager_win._pick_hardware_serial(
        "INTERNAL_NVME_SN",
        {"usb_parent_serial": "0123456789AB", "serial": "INTERNAL_NVME_SN"},
    )
    assert chosen == "0123456789AB"


# --- ETAP 3.0 /api/usb-login verification ---

class _FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class _FakeSession:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def test_verify_flash_registered_success(tmp_path):
    session = _FakeSession(
        [
            _FakeResponse(
                200,
                {
                    "registered": True,
                    "user": {
                        "uid": "123456789",
                        "uname": "Ahmet Yılmaz",
                        "role": "Öğretmen",
                        "institution_name": "Selçuklu MTAL",
                    },
                },
            )
        ]
    )
    dev = {
        "mountpoint": str(tmp_path),
        "uuid": "223c-f3f8",
        "serial": "4C530001230415112345",
        "size_bytes": 32_000_000_000,
    }
    res = flash_verify.verify_flash(dev, check_server=True, session=session)
    assert res["ok"] is True
    assert res["owner"]["name"] == "Ahmet Yılmaz"
    assert res["owner"]["institution"] == "Selçuklu MTAL"
    assert res["owner"]["eba_id_masked"] == "123***789"
    assert session.calls[0][0].endswith("/api/usb-login")
    assert session.calls[0][1]["json"] == {
        "uuid": "223c-f3f8",
        "usb_serial": "4C530001230415112345",
    }


def test_verify_flash_serial_mismatch_and_not_registered(tmp_path):
    dev = {
        "mountpoint": str(tmp_path),
        "uuid": "223c-f3f8",
        "serial": "CLONED999",
        "size_bytes": 16_000_000_000,
    }

    session_mm = _FakeSession(
        [_FakeResponse(200, {"registered": False, "reason": "serial_mismatch"})]
    )
    res_mm = flash_verify.verify_flash(dev, check_server=True, session=session_mm)
    assert res_mm["ok"] is False
    eba_chk = next(c for c in res_mm["checks"] if c[0] == "EBA kaydı")
    assert eba_chk[1] is False
    assert "serial_mismatch" in eba_chk[2]

    session_nr = _FakeSession(
        [_FakeResponse(200, {"registered": False, "reason": "not_registered"})]
    )
    res_nr = flash_verify.verify_flash(dev, check_server=True, session=session_nr)
    assert res_nr["ok"] is False
    eba_chk2 = next(c for c in res_nr["checks"] if c[0] == "EBA kaydı")
    assert eba_chk2[1] is False
    assert "kayıtlı değil" in eba_chk2[2]


def test_lookup_usb_retries_5xx_and_fails_fast_401():
    # 500 followed by 200 succeeds on retry
    s_retry = _FakeSession(
        [
            _FakeResponse(502, {}),
            _FakeResponse(200, {"registered": False, "reason": "not_registered"}),
        ]
    )
    payload = flash_verify.lookup_usb(
        "223c-f3f8", retries=2, retry_delay=0, session=s_retry
    )
    assert payload["registered"] is False
    assert len(s_retry.calls) == 2

    # 401 fails immediately without retrying
    s_401 = _FakeSession([_FakeResponse(401, {}), _FakeResponse(200, {"registered": True})])
    with pytest.raises(flash_verify.ApiError) as ei:
        flash_verify.lookup_usb("223c-f3f8", retries=2, retry_delay=0, session=s_401)
    assert ei.value.code == "unauthorized"
    assert len(s_401.calls) == 1


# --- MainWindow ETAP 3.0 UI smoke tests ---

def test_main_window_etap3_ui_states(monkeypatch):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    import main_window

    app = QApplication.instance() or QApplication([])

    # Avoid real network/USB probing during unit test
    monkeypatch.setattr(main_window.sungur_client, "is_sungur_online", lambda *a, **kw: False)
    monkeypatch.setattr(main_window.usb_manager_win, "list_usb_devices_win", lambda: [])

    win = main_window.MainWindow(base_url="https://usb-register.eba.gov.tr/")
    # Stop background timers so test exits cleanly
    if win._usb_timer:
        win._usb_timer.stop()
    if win._sungur_timer:
        win._sungur_timer.stop()

    # 1. Empty state
    assert win.usb_stack.currentIndex() == 0
    assert win.lbl_empty_title.text() == "USB Bellek Takın"
    assert not win.btn_register.isEnabled()
    assert not win.btn_copy_link.isEnabled()

    # 2. Valid USB device
    valid_dev = {
        "device": "E:\\",
        "mountpoint": "E:\\",
        "uuid": "223c-f3f8",
        "fstype": "FAT32",
        "label": "OGRETMEN",
        "brand": "SanDisk",
        "model": "Ultra",
        "name": "OGRETMEN",
        "size_bytes": 32_000_000_000,
        "serial": "4C530001230415112345",
        "error": "",
        "partition_style": "MBR",
    }
    win._apply_devices([valid_dev])
    assert win.usb_stack.currentIndex() == 1
    assert win.lbl_brand_name.text() == "SanDisk / OGRETMEN"
    assert win.lbl_capacity.text() == "32.0 GB"
    assert win.lbl_serial.text() == "4C530001230415112345"
    assert win.lbl_uuid.text() == "223c-f3f8"
    assert win.btn_register.isEnabled()
    assert win.btn_copy_link.isEnabled()

    # Copy registration link copies valid ETAP 3.0 URL
    win.on_copy_clicked()
    copied = QApplication.clipboard().text()
    assert copied.startswith("https://usb-register.eba.gov.tr/?")
    assert "uuid=223c-f3f8" in copied
    assert "usb_serial=4C530001230415112345" in copied

    # 3. Invalid / unreadable USB stays visible with error message and disabled buttons
    bad_dev = dict(valid_dev)
    bad_dev["uuid"] = ""
    bad_dev["error"] = "USB bellekte geçerli bir dosya sistemi UUID'si bulunamadı."
    win._apply_devices([bad_dev])
    assert win.usb_stack.currentIndex() == 1
    assert not win.btn_register.isEnabled()
    assert not win.btn_copy_link.isEnabled()
    assert "UUID" in win.lbl_usb_status.text()

    win.close()
