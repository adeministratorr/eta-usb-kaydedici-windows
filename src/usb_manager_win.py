"""Windows USB detection, hardware metadata extraction, and ETAP 3.0 URL helpers.

Upstream parity references:
- eta-usb-register 3.0.1 (src/Usb.py, src/Main.py, src/Utils.py)
- eta-usb-login 0.6.1 (src/usb.py, src/register_api.py)

In ETAP 3.0+, no credentials file is written to the USB drive. Instead, the
client reads:
1. Partition filesystem UUID (FAT/FAT32/exFAT `xxxx-xxxx` lowercase) or falls
   back to partition UUID / PARTUUID (GPT GUID or MBR `disksig-partnum`) for
   NTFS and other filesystems whose fs UUID does not match UUID_RE.
2. Hardware USB serial number (iSerial) via IOCTL_STORAGE_QUERY_PROPERTY or
   WMI Win32_DiskDrive.
3. Brand, model/label name, and disk capacity in bytes.

These values are appended as query parameters to https://usb-register.eba.gov.tr/
and opened in the user's default web browser for EBA pairing.
"""

from __future__ import annotations

import os
import re
import struct
import sys
import uuid as uuid_lib
import webbrowser
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DEFAULT_REGISTER_URL = "https://usb-register.eba.gov.tr/"

UUID_RE = re.compile(
    r"^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    r"|[0-9a-f]{8}-[0-9a-f]{2}"
    r"|[0-9a-f]{4}-[0-9a-f]{4})$",
    re.IGNORECASE,
)

# Kept for backward compatibility with legacy checks/imports
FAT_SERIAL_RE = re.compile(r"^[0-9A-F]{4}-[0-9A-F]{4}$")
FAT_FS_TYPES = {"FAT", "FAT12", "FAT16", "FAT32", "EXFAT"}
ISO_FS_TYPES = {"CDFS", "UDF"}
ALLOWED_FS = FAT_FS_TYPES | {"NTFS"}

DRIVE_REMOVABLE = 2
DRIVE_FIXED = 3

# Windows IOCTL constants
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
IOCTL_DISK_GET_PARTITION_INFO_EX = 0x00070048
IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C
IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS = 0x00560000

STORAGE_PROPERTY_DEVICE = 0
STORAGE_PROPERTY_ADAPTER = 1
BUS_TYPE_USB = 7

GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3

PARTITION_STYLE_MBR = 0
PARTITION_STYLE_GPT = 1
PARTITION_STYLE_RAW = 2

_GENERIC_VENDORS = {
    "usb",
    "generic",
    "unknown",
    "(standard disk drives)",
    "standard disk drives",
    "(standart disk sürücüleri)",
    "standart disk sürücüleri",
}


class UsbError(RuntimeError):
    """USB detection error that can be shown in the interface."""


@dataclass(frozen=True)
class UsbDevice:
    """Represents a detected USB drive (mirrors upstream eta-usb-register 3.0.1)."""

    device: str
    mountpoint: str
    uuid: str
    fstype: str
    label: str
    brand: str
    model: str
    name: str
    size_bytes: int
    serial: str
    error: str = ""
    partition_style: str = ""  # "GPT", "MBR", "RAW", or ""

    @property
    def is_valid(self) -> bool:
        return bool(self.uuid) and not self.error

    def to_dict(self) -> dict:
        """Return a dict representation for callers expecting dict-style access."""
        return {
            "device": self.device,
            "mountpoint": self.mountpoint,
            "uuid": self.uuid,
            "fstype": self.fstype,
            "label": self.label,
            "brand": self.brand,
            "model": self.model,
            "name": self.name,
            "size_bytes": self.size_bytes,
            "serial": self.serial,
            "error": self.error,
            "blocked_reason": self.error,
            "partition_style": self.partition_style,
            "is_valid": self.is_valid,
        }


def get_register_base_url() -> str:
    """Return configured registration base URL (supports REGISTER_URL env override)."""
    return (os.environ.get("REGISTER_URL") or "").strip() or DEFAULT_REGISTER_URL


def format_win_serial(dword: int) -> str:
    """Format a 32-bit Windows FAT/exFAT volume serial as uppercase XXXX-XXXX."""
    dword &= 0xFFFFFFFF
    return f"{(dword >> 16) & 0xFFFF:04X}-{dword & 0xFFFF:04X}"


def format_win_uuid(dword: int) -> str:
    """Format a 32-bit Windows FAT/exFAT volume serial as lowercase xxxx-xxxx UUID."""
    dword &= 0xFFFFFFFF
    if dword == 0:
        return ""
    return f"{(dword >> 16) & 0xFFFF:04x}-{dword & 0xFFFF:04x}"


def normalize_uuid(value: str) -> str:
    """Validate and normalize a USB filesystem or partition UUID to lowercase."""
    cleaned = str(value or "").strip().lower()
    if not UUID_RE.fullmatch(cleaned):
        raise ValueError("Geçersiz UUID biçimi.")
    return cleaned


def is_valid_uuid(value: str) -> bool:
    """Return True if value matches ETAP 3.0 UUID_RE."""
    cleaned = str(value or "").strip().lower()
    return bool(cleaned and UUID_RE.fullmatch(cleaned))


def format_size_bytes(size_bytes: int) -> str:
    """Format disk capacity in human-readable decimal units (SI, matching GLib.format_size)."""
    try:
        size = int(size_bytes or 0)
    except (TypeError, ValueError):
        return "—"
    if size <= 0:
        return "—"
    units = ("B", "KB", "MB", "GB", "TB")
    val = float(size)
    for unit in units:
        if val < 1000.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(val)} B"
            return f"{val:.1f} {unit}"
        val /= 1000.0
    return f"{size} B"


def usb_brand(vendor: str, model: str) -> str:
    """Derive USB brand from vendor/model, matching upstream eta-usb-register 3.0.1."""
    vendor_clean = _clean_text(vendor)
    model_clean = _clean_text(model)
    if vendor_clean and vendor_clean.lower() not in _GENERIC_VENDORS:
        return vendor_clean[:80]
    if model_clean:
        return model_clean.split()[0][:80]
    return vendor_clean[:80]


def build_register_url(
    base_url: str,
    uuid: str,
    usb_name: str | None = None,
    usb_size_bytes: int | None = None,
    usb_brand: str | None = None,
    usb_serial: str | None = None,
) -> str:
    """Build the ETAP 3.0 registration URL with UUID and USB hardware metadata."""
    norm_uuid = normalize_uuid(uuid)
    parts = urlsplit((base_url or "").strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("REGISTER_URL http veya https ile başlamalıdır.")
    if parts.username or parts.password:
        raise ValueError("REGISTER_URL kimlik bilgisi içeremez.")

    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in {"uuid", "usb_name", "usb_size", "usb_brand", "usb_serial"}
    ]
    query.append(("uuid", norm_uuid))
    if usb_brand:
        brand_val = _clean_text(usb_brand)[:80]
        if brand_val:
            query.append(("usb_brand", brand_val))
    if usb_name:
        name_val = _clean_text(usb_name)[:120]
        if name_val:
            query.append(("usb_name", name_val))
    if usb_size_bytes and int(usb_size_bytes) > 0:
        query.append(("usb_size", str(int(usb_size_bytes))))
    if usb_serial:
        serial_val = _clean_text(usb_serial)[:256]
        if serial_val:
            query.append(("usb_serial", serial_val))

    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path or "/", urlencode(query), "")
    )


def open_browser(url: str) -> bool:
    """Open URL in the user's default web browser (Windows os.startfile + webbrowser fallback)."""
    parts = urlsplit((url or "").strip())
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return False

    if sys.platform == "win32" and hasattr(os, "startfile"):
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return True
        except OSError:
            pass

    try:
        if webbrowser.open(url, new=2, autoraise=True):
            return True
    except webbrowser.Error:
        pass
    return False


def _clean_text(value: object) -> str:
    """Safely convert potentially malformed labels/strings to clean UTF-8 text."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        text = value.decode("utf-8", errors="replace")
    else:
        text = str(value)
    # Strip embedded NUL bytes and control characters
    text = text.replace("\x00", "")
    text = "".join(ch if (ch.isprintable() or ch == " ") else " " for ch in text)
    return " ".join(text.split()).strip()


def _read_c_string(buf: bytes, offset: int) -> str:
    """Read a null-terminated ASCII/UTF-8 string from a Windows IOCTL descriptor buffer."""
    if offset <= 0 or offset >= len(buf):
        return ""
    end = buf.find(b"\x00", offset)
    if end == -1:
        end = len(buf)
    raw = buf[offset:end]
    return _clean_text(raw.decode("utf-8", errors="replace"))


def parse_storage_device_descriptor(buf: bytes) -> dict:
    """Parse Windows STORAGE_DEVICE_DESCRIPTOR binary buffer.

    Returns dict with keys: bus_type (int), vendor (str), model (str), serial (str).
    Layout (standard 32-bit/64-bit Windows ABI):
      0..4   Version (ULONG)
      4..8   Size (ULONG)
      8      DeviceType (UCHAR)
      9      DeviceTypeModifier (UCHAR)
      10     RemovableMedia (BOOLEAN)
      11     CommandQueueing (BOOLEAN)
      12..16 VendorIdOffset (ULONG)
      16..20 ProductIdOffset (ULONG)
      20..24 ProductRevisionOffset (ULONG)
      24..28 SerialNumberOffset (ULONG)
      28..32 BusType (STORAGE_BUS_TYPE / ULONG)
    """
    if not buf or len(buf) < 32:
        return {"bus_type": 0, "vendor": "", "model": "", "serial": ""}

    vendor_off, product_off, _rev_off, serial_off, bus_type = struct.unpack_from(
        "<IIIII", buf, 12
    )
    return {
        "bus_type": bus_type,
        "vendor": _read_c_string(buf, vendor_off),
        "model": _read_c_string(buf, product_off),
        "serial": _read_c_string(buf, serial_off)[:256],
    }


def parse_storage_adapter_descriptor(buf: bytes) -> int:
    """Parse BusType (UCHAR at offset 24) from Windows STORAGE_ADAPTER_DESCRIPTOR.

    USB-NVMe and UASP enclosures often report BusType=NVMe(17) or SCSI(1) in
    StorageDeviceProperty while reporting BusType=USB(7) in StorageAdapterProperty.
    """
    if not buf or len(buf) < 25:
        return 0
    return int(buf[24])


def parse_volume_disk_extents(buf: bytes) -> int | None:
    """Parse first DiskNumber (ULONG at offset 8) from VOLUME_DISK_EXTENTS."""
    if not buf or len(buf) < 12:
        return None
    count = struct.unpack_from("<I", buf, 0)[0]
    if count < 1:
        return None
    return int(struct.unpack_from("<I", buf, 8)[0])


def parse_pnp_usb_chain(device_ids: list[str]) -> tuple[bool, str]:
    """Inspect a Windows PnP ancestor device ID chain for USB bus membership and iSerial.

    Mirrors Linux sysfs walking in eta-usb-register 3.0.1 (`realpath` containing 'usb'
    and reading `serial` at the USB device node with `idVendor`).

    Returns (is_usb, usb_bridge_iserial).
    """
    is_usb = False
    bridge_serial = ""
    for raw_id in device_ids or []:
        dev_id = _clean_text(raw_id)
        if not dev_id:
            continue
        upper = dev_id.upper()
        if (
            upper.startswith(("USB\\", "USBSTOR\\", "USB4\\", "UASPSTOR\\"))
            or "\\USBSTOR" in upper
            or "UASP" in upper
            or "THUNDERBOLT" in upper
        ):
            is_usb = True
        # USB\VID_xxxx&PID_xxxx\<iSerial> is the exact USB bridge node matching Linux sysfs
        if not bridge_serial and upper.startswith("USB\\VID_") and "\\" in dev_id:
            instance = dev_id.rsplit("\\", 1)[-1].strip()
            if instance and "&" not in instance:
                bridge_serial = instance[:256]
    return is_usb, bridge_serial


def parse_partition_info_ex(buf: bytes) -> dict:
    """Parse Windows PARTITION_INFORMATION_EX binary buffer.

    Returns dict with keys: style ("MBR"|"GPT"|"RAW"|""), partition_number (int),
    gpt_guid (str, lowercase if GPT).

    Layout (8-byte aligned on x86/x64):
      0..4   PartitionStyle (DWORD: 0=MBR, 1=GPT, 2=RAW)
      8..16  StartingOffset (LARGE_INTEGER)
      16..24 PartitionLength (LARGE_INTEGER)
      24..28 PartitionNumber (DWORD)
      28     RewritePartition (BOOLEAN)
      32..   Union:
             GPT: 32..48 PartitionType (GUID), 48..64 PartitionId (GUID)
    """
    if not buf or len(buf) < 32:
        return {"style": "", "partition_number": 0, "gpt_guid": ""}

    style_code = struct.unpack_from("<I", buf, 0)[0]
    part_num = struct.unpack_from("<I", buf, 24)[0]

    if style_code == PARTITION_STYLE_GPT:
        gpt_guid = ""
        if len(buf) >= 64:
            try:
                guid_bytes = buf[48:64]
                if any(guid_bytes):
                    gpt_guid = str(uuid_lib.UUID(bytes_le=guid_bytes)).lower()
            except Exception:
                gpt_guid = ""
        return {"style": "GPT", "partition_number": part_num, "gpt_guid": gpt_guid}
    if style_code == PARTITION_STYLE_MBR:
        return {"style": "MBR", "partition_number": part_num, "gpt_guid": ""}
    if style_code == PARTITION_STYLE_RAW:
        return {"style": "RAW", "partition_number": part_num, "gpt_guid": ""}
    return {"style": "", "partition_number": part_num, "gpt_guid": ""}


def format_mbr_partuuid(disk_signature: int, partition_number: int) -> str:
    """Format an MBR PARTUUID matching Linux blkid/udev (`xxxxxxxx-01`)."""
    try:
        sig = int(disk_signature) & 0xFFFFFFFF
        pnum = int(partition_number)
    except (TypeError, ValueError):
        return ""
    if sig == 0 or pnum <= 0 or pnum > 255:
        return ""
    return f"{sig:08x}-{pnum:02x}"


def extract_pnp_usb_serial(pnp_device_id: str) -> str:
    """Extract real hardware iSerial from a Windows USBSTOR PNPDeviceID.

    Example real iSerial:
      USBSTOR\\DISK&VEN_SANDISK&PROD_ULTRA&REV_1.00\\4C530001230415112345&0
      -> "4C530001230415112345"

    Example Windows-synthesized port instance ID (drive has NO iSerial):
      USBSTOR\\DISK&VEN_GENERIC&PROD_FLASH&REV_8.07\\6&1A2B3C4D&0&0
      -> "" (contains '&' after stripping trailing '&0', so rejected)
    """
    raw = _clean_text(pnp_device_id)
    if not raw or "\\" not in raw:
        return ""
    instance = raw.rsplit("\\", 1)[-1].strip()
    if not instance:
        return ""
    # Strip trailing USBSTOR LUN suffix like "&0"
    instance = re.sub(r"&\d+$", "", instance)
    # Remaining '&' indicates Windows generated a port-based ID (e.g. "6&1a2b3c4d&0")
    if "&" in instance:
        return ""
    return instance[:256]


def _drive_type(mountpoint: str) -> int | None:
    """Windows drive type (2=Removable, 3=Fixed, 5=CDROM...). None if unavailable."""
    try:
        import win32file  # type: ignore
        return win32file.GetDriveType(mountpoint)
    except Exception:
        pass
    try:
        import ctypes
        t = ctypes.windll.kernel32.GetDriveTypeW(mountpoint)
        return int(t) if t else None
    except Exception:
        return None


def _mount_letter(mountpoint: str) -> str:
    mp = (mountpoint or "").upper()
    return mp[:2] if len(mp) >= 2 and mp[1] == ":" else mp


def _volume_device_path(mountpoint: str) -> str:
    letter = _mount_letter(mountpoint)
    if len(letter) == 2 and letter[1] == ":":
        return "\\\\.\\" + letter
    return mountpoint


def _get_kernel32():
    """Return kernel32 with explicit 64-bit-safe HANDLE prototypes."""
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.windll.kernel32
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
    ]
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.DeviceIoControl.argtypes = [
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    k32.DeviceIoControl.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.restype = wintypes.BOOL
    return k32


def _open_device_handle(device_path: str, desired_access: int = 0):
    """Open a Windows volume or PhysicalDrive handle safely on 32/64-bit Python."""
    k32 = _get_kernel32()
    h = k32.CreateFileW(
        device_path,
        desired_access,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if h in (None, 0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF):
        return None
    return h


def _open_volume_handle(mountpoint: str, desired_access: int = 0):
    """Open a Windows volume handle with 64-bit-safe CreateFileW."""
    return _open_device_handle(_volume_device_path(mountpoint), desired_access)


def _query_storage_property_raw(device_path: str, property_id: int) -> bytes:
    """Run IOCTL_STORAGE_QUERY_PROPERTY on a volume or PhysicalDrive path."""
    try:
        import ctypes
        from ctypes import wintypes

        k32 = _get_kernel32()
    except Exception:
        return b""

    h = _open_device_handle(device_path, 0)
    if h is None:
        return b""
    try:
        # STORAGE_PROPERTY_QUERY{PropertyId, QueryType=0, AdditionalParameters}
        query = (ctypes.c_byte * 12)()
        struct.pack_into("<II", query, 0, int(property_id), 0)
        out = (ctypes.c_byte * 1024)()
        ret_len = wintypes.DWORD(0)
        ok = k32.DeviceIoControl(
            h,
            IOCTL_STORAGE_QUERY_PROPERTY,
            query,
            12,
            out,
            1024,
            ctypes.byref(ret_len),
            None,
        )
        if not ok or ret_len.value <= 0:
            return b""
        return bytes(out[: ret_len.value])
    except Exception:
        return b""
    finally:
        try:
            k32.CloseHandle(h)
        except Exception:
            pass


def _query_volume_disk_number(mountpoint: str) -> int | None:
    """Resolve physical disk index (e.g. 1 for PhysicalDrive1) via IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS."""
    try:
        import ctypes
        from ctypes import wintypes

        k32 = _get_kernel32()
    except Exception:
        return None

    for access in (0, GENERIC_READ):
        h = _open_volume_handle(mountpoint, access)
        if h is None:
            continue
        try:
            out = (ctypes.c_byte * 256)()
            ret_len = wintypes.DWORD(0)
            ok = k32.DeviceIoControl(
                h,
                IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS,
                None,
                0,
                out,
                256,
                ctypes.byref(ret_len),
                None,
            )
            if ok and ret_len.value >= 12:
                return parse_volume_disk_extents(bytes(out[: ret_len.value]))
        except Exception:
            pass
        finally:
            try:
                k32.CloseHandle(h)
            except Exception:
                pass
    return None


def _query_storage_descriptor(mountpoint: str) -> dict:
    """Query STORAGE_DEVICE_DESCRIPTOR + STORAGE_ADAPTER_DESCRIPTOR.

    Checks both the volume handle and (if needed) the backing PhysicalDriveN
    handle so USB-NVMe / UASP enclosures are reliably detected.
    """
    empty = {"bus_type": 0, "adapter_bus_type": 0, "vendor": "", "model": "", "serial": ""}
    vol_path = _volume_device_path(mountpoint)

    raw_dev = _query_storage_property_raw(vol_path, STORAGE_PROPERTY_DEVICE)
    raw_adp = _query_storage_property_raw(vol_path, STORAGE_PROPERTY_ADAPTER)

    parsed = parse_storage_device_descriptor(raw_dev)
    adp_bus = parse_storage_adapter_descriptor(raw_adp)

    # Some USB-NVMe/UASP drivers only answer adapter/device properties on PhysicalDriveN
    if parsed.get("bus_type") != BUS_TYPE_USB and adp_bus != BUS_TYPE_USB:
        disk_num = _query_volume_disk_number(mountpoint)
        if disk_num is not None:
            phys_path = f"\\\\.\\PhysicalDrive{disk_num}"
            raw_dev_p = _query_storage_property_raw(phys_path, STORAGE_PROPERTY_DEVICE)
            raw_adp_p = _query_storage_property_raw(phys_path, STORAGE_PROPERTY_ADAPTER)
            parsed_p = parse_storage_device_descriptor(raw_dev_p)
            adp_bus_p = parse_storage_adapter_descriptor(raw_adp_p)
            if parsed_p.get("bus_type") == BUS_TYPE_USB or not parsed.get("model"):
                for k in ("bus_type", "vendor", "model", "serial"):
                    if parsed_p.get(k):
                        parsed[k] = parsed_p[k]
            if adp_bus_p:
                adp_bus = adp_bus_p

    if not parsed:
        return empty
    parsed["adapter_bus_type"] = adp_bus
    return parsed


def _walk_pnp_usb_ancestor(pnp_device_id: str) -> tuple[bool, str]:
    """Walk Windows PnP parent tree via cfgmgr32.dll without requiring admin privileges.

    Returns (is_usb, usb_bridge_iserial).
    """
    pnp_id = _clean_text(pnp_device_id)
    if not pnp_id:
        return False, ""

    chain = [pnp_id]
    try:
        import ctypes
        from ctypes import wintypes

        cfg = ctypes.windll.cfgmgr32
        cfg.CM_Locate_DevNodeW.argtypes = [
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPCWSTR,
            wintypes.ULONG,
        ]
        cfg.CM_Locate_DevNodeW.restype = wintypes.DWORD
        cfg.CM_Get_Parent.argtypes = [
            ctypes.POINTER(wintypes.DWORD),
            wintypes.DWORD,
            wintypes.ULONG,
        ]
        cfg.CM_Get_Parent.restype = wintypes.DWORD
        cfg.CM_Get_Device_IDW.argtypes = [
            wintypes.DWORD,
            wintypes.LPWSTR,
            wintypes.ULONG,
            wintypes.ULONG,
        ]
        cfg.CM_Get_Device_IDW.restype = wintypes.DWORD

        devinst = wintypes.DWORD(0)
        if cfg.CM_Locate_DevNodeW(ctypes.byref(devinst), pnp_id, 0) == 0:
            cur = devinst.value
            buf = ctypes.create_unicode_buffer(512)
            for _ in range(16):
                parent = wintypes.DWORD(0)
                if cfg.CM_Get_Parent(ctypes.byref(parent), cur, 0) != 0:
                    break
                cur = parent.value
                if cfg.CM_Get_Device_IDW(cur, buf, 512, 0) != 0:
                    break
                anc_id = _clean_text(buf.value)
                if not anc_id:
                    break
                chain.append(anc_id)
                if anc_id.upper().startswith("HTREE\\ROOT"):
                    break
    except Exception:
        pass

    return parse_pnp_usb_chain(chain)


def _query_partition_info(mountpoint: str) -> dict:
    """Query PARTITION_INFORMATION_EX via IOCTL_DISK_GET_PARTITION_INFO_EX."""
    empty = {"style": "", "partition_number": 0, "gpt_guid": ""}
    try:
        import ctypes
        from ctypes import wintypes

        k32 = _get_kernel32()
    except Exception:
        return empty

    for access in (0, GENERIC_READ):
        h = _open_volume_handle(mountpoint, access)
        if h is None:
            continue
        try:
            out = (ctypes.c_byte * 256)()
            ret_len = wintypes.DWORD(0)
            ok = k32.DeviceIoControl(
                h,
                IOCTL_DISK_GET_PARTITION_INFO_EX,
                None,
                0,
                out,
                256,
                ctypes.byref(ret_len),
                None,
            )
            if ok and ret_len.value >= 32:
                return parse_partition_info_ex(bytes(out[: ret_len.value]))
        except Exception:
            pass
        finally:
            try:
                k32.CloseHandle(h)
            except Exception:
                pass
    return empty


def _is_usb_bus(mountpoint: str) -> bool:
    """Return True if the volume or its adapter resides on a USB bus (BusTypeUsb == 7)."""
    desc = _query_storage_descriptor(mountpoint)
    return (
        desc.get("bus_type") == BUS_TYPE_USB
        or desc.get("adapter_bus_type") == BUS_TYPE_USB
    )


def _normalize_guid_str(raw: object) -> str:
    s = _clean_text(raw).strip("{}").lower()
    return s if is_valid_uuid(s) else ""


def _msft_storage_metadata_by_letter() -> dict[str, dict]:
    """Query Windows Storage WMI (root\\Microsoft\\Windows\\Storage) for BusType & GPT Guid.

    Reliable for UASP/USB-NVMe enclosures (MSFT_Disk.BusType == 7) and provides
    MSFT_Partition.Guid for NTFS GPT drives even when raw volume IOCTL is restricted.
    """
    out: dict[str, dict] = {}
    try:
        import win32com.client  # type: ignore

        svc = win32com.client.GetObject(r"winmgmts:\\.\root\Microsoft\Windows\Storage")
        disks_by_num: dict[int, dict] = {}
        for d in svc.ExecQuery("SELECT * FROM MSFT_Disk"):
            try:
                num = int(getattr(d, "Number", -1))
                if num < 0:
                    continue
                disks_by_num[num] = {
                    "msft_bus_type": int(getattr(d, "BusType", 0) or 0),
                    "is_system": bool(getattr(d, "IsSystem", False)),
                    "is_boot": bool(getattr(d, "IsBoot", False)),
                    "size_bytes": max(0, int(getattr(d, "Size", 0) or 0)),
                    "model": _clean_text(getattr(d, "Model", "")),
                    "manufacturer": _clean_text(getattr(d, "Manufacturer", "")),
                    "serial": _clean_text(getattr(d, "SerialNumber", ""))[:256],
                    "signature": int(getattr(d, "Signature", 0) or 0) & 0xFFFFFFFF,
                }
            except Exception:
                continue

        for p in svc.ExecQuery("SELECT * FROM MSFT_Partition"):
            try:
                raw_dl = getattr(p, "DriveLetter", None)
                if isinstance(raw_dl, int):
                    dl = chr(raw_dl).upper() if (65 <= raw_dl <= 90 or 97 <= raw_dl <= 122) else ""
                else:
                    dl = _clean_text(raw_dl).upper()
                if not dl or len(dl) != 1 or not dl.isalpha():
                    continue
                letter = f"{dl}:"
                disk_num = int(getattr(p, "DiskNumber", -1))
                part_num = int(getattr(p, "PartitionNumber", 0) or 0)
                part_guid = _normalize_guid_str(getattr(p, "Guid", ""))
                dinfo = dict(disks_by_num.get(disk_num) or {})
                dinfo["disk_number"] = disk_num
                dinfo["partition_number"] = part_num
                if part_guid:
                    dinfo["msft_part_guid"] = part_guid
                out[letter] = dinfo
            except Exception:
                continue
    except Exception:
        return {}
    return out


def _wmi_disk_metadata_by_letter() -> dict[str, dict]:
    """Map logical drive letters (e.g. 'E:') to physical disk metadata via WMI + cfgmgr32.

    Combines Win32_DiskDrive, MSFT_Disk/MSFT_Partition, and cfgmgr32 PnP parent
    walking so USB-NVMe / UASP enclosures are detected even when InterfaceType='SCSI'.
    """
    result: dict[str, dict] = {}
    com_init = False
    try:
        import pythoncom  # type: ignore

        pythoncom.CoInitialize()
        com_init = True
    except Exception:
        pass

    try:
        # 1. Start with Windows Storage API metadata (MSFT_Disk / MSFT_Partition)
        msft_map = _msft_storage_metadata_by_letter()
        for letter, minfo in msft_map.items():
            result[letter] = dict(minfo)

        # 2. Merge Win32_DiskDrive metadata + cfgmgr32 USB ancestor detection
        import win32com.client  # type: ignore

        wmi = win32com.client.GetObject("winmgmts:")
        drives = wmi.ExecQuery(
            "SELECT DeviceID, Index, InterfaceType, Model, Manufacturer, Size, "
            "SerialNumber, PNPDeviceID, Signature FROM Win32_DiskDrive"
        )
        for dd in drives:
            try:
                did = str(dd.DeviceID).replace("'", "''")
                iface = _clean_text(getattr(dd, "InterfaceType", "")).upper()
                model = _clean_text(getattr(dd, "Model", ""))
                manuf = _clean_text(getattr(dd, "Manufacturer", ""))
                pnp_id = _clean_text(getattr(dd, "PNPDeviceID", ""))
                wmi_serial = _clean_text(getattr(dd, "SerialNumber", ""))
                pnp_is_usb, usb_parent_serial = _walk_pnp_usb_ancestor(pnp_id)
                try:
                    disk_idx = int(getattr(dd, "Index", -1))
                except (TypeError, ValueError):
                    disk_idx = -1
                try:
                    size_bytes = max(0, int(getattr(dd, "Size", 0) or 0))
                except (TypeError, ValueError):
                    size_bytes = 0
                try:
                    signature = int(getattr(dd, "Signature", 0) or 0) & 0xFFFFFFFF
                except (TypeError, ValueError):
                    signature = 0

                parts = wmi.ExecQuery(
                    "ASSOCIATORS OF {Win32_DiskDrive.DeviceID='%s'} "
                    "WHERE AssocClass=Win32_DiskDriveToDiskPartition" % did
                )
                for part in parts:
                    try:
                        pid = str(part.DeviceID).replace("'", "''")
                        try:
                            p_index = int(getattr(part, "Index", 0))
                            part_num = p_index + 1
                        except (TypeError, ValueError):
                            part_num = 0
                        lds = wmi.ExecQuery(
                            "ASSOCIATORS OF {Win32_DiskPartition.DeviceID='%s'} "
                            "WHERE AssocClass=Win32_LogicalDiskToPartition" % pid
                        )
                        for ld in lds:
                            try:
                                letter = _mount_letter(str(ld.DeviceID))
                                if not letter:
                                    continue
                                merged = dict(result.get(letter) or {})
                                merged.update(
                                    {
                                        "interface": iface,
                                        "disk_number": disk_idx if disk_idx >= 0 else merged.get("disk_number", -1),
                                        "model": model or merged.get("model", ""),
                                        "manufacturer": manuf or merged.get("manufacturer", ""),
                                        "size_bytes": size_bytes or merged.get("size_bytes", 0),
                                        "serial": wmi_serial[:256] or merged.get("serial", ""),
                                        "pnp_id": pnp_id,
                                        "pnp_is_usb": pnp_is_usb,
                                        "usb_parent_serial": usb_parent_serial,
                                        "signature": signature or merged.get("signature", 0),
                                        "partition_number": merged.get("partition_number") or part_num,
                                    }
                                )
                                result[letter] = merged
                            except Exception:
                                continue
                    except Exception:
                        continue
            except Exception:
                continue
    except Exception:
        pass
    finally:
        if com_init:
            try:
                import pythoncom  # type: ignore

                pythoncom.CoUninitialize()
            except Exception:
                pass
    return result


def _is_external_usb_fixed_drive(letter: str, desc: dict, wmi_info: dict) -> bool:
    """Decide whether a DRIVE_FIXED volume is an external USB SSD/HDD/NVMe enclosure.

    Never returns True for the Windows system/boot drive.
    """
    sys_drive = _mount_letter(os.environ.get("SystemDrive", "C:"))
    if letter and sys_drive and letter == sys_drive:
        return False

    info = wmi_info or {}
    if info.get("is_system") or info.get("is_boot"):
        return False

    d = desc or {}
    if d.get("bus_type") == BUS_TYPE_USB or d.get("adapter_bus_type") == BUS_TYPE_USB:
        return True
    if str(info.get("interface") or "").upper() == "USB":
        return True
    if info.get("msft_bus_type") == BUS_TYPE_USB:
        return True
    if info.get("pnp_is_usb"):
        return True
    return False


def _usb_drive_letters_wmi() -> set[str] | None:
    """Return drive letters attached to USB bus via WMI/cfgmgr32 (backward-compatible helper)."""
    meta = _wmi_disk_metadata_by_letter()
    if not meta:
        return None
    return {
        letter
        for letter, info in meta.items()
        if _is_external_usb_fixed_drive(letter, {}, info)
    }


def _pick_hardware_serial(desc_serial: str, wmi_info: dict) -> str:
    """Choose the best real hardware iSerial value across USB bridge, IOCTL, and WMI.

    Prefers the USB bridge node's iSerial (from cfgmgr32 USB\\VID_...\\<iSerial>)
    so USB-NVMe enclosures match Linux's /sys/block/sdX/.../idVendor/../serial.
    """
    info = wmi_info or {}
    for candidate in (
        info.get("usb_parent_serial", ""),
        desc_serial,
        info.get("serial", ""),
        extract_pnp_usb_serial(info.get("pnp_id", "")),
    ):
        cleaned = _clean_text(candidate)[:256]
        if cleaned and "&" not in cleaned:
            return cleaned
    return ""


def _resolve_partition_uuid(
    fstype: str,
    vol_serial_dw: int,
    part_info: dict,
    wmi_info: dict,
) -> str:
    """Resolve USB partition UUID following exact Linux eta-usb-register/login priority.

    1. For FAT12/FAT16/FAT32/exFAT: filesystem UUID (`xxxx-xxxx` lowercase from
       VolumeSerialNumber), which matches Linux `ID_FS_UUID`.
    2. For NTFS (whose Linux ID_FS_UUID is 16-hex without hyphen and rejected by
       UUID_RE) or when VolumeSerialNumber is missing/zero: PARTUUID
       (GPT PartitionId GUID or MBR `{disk_signature:08x}-{part_num:02x}`).
    """
    fs_upper = (fstype or "").upper()
    if fs_upper in FAT_FS_TYPES and vol_serial_dw:
        fat_uuid = format_win_uuid(vol_serial_dw)
        if is_valid_uuid(fat_uuid):
            return fat_uuid

    # Fallback / NTFS path: PARTUUID (matching Linux ID_PART_ENTRY_UUID)
    style = (part_info or {}).get("style", "")
    gpt_guid = (part_info or {}).get("gpt_guid", "") or (wmi_info or {}).get("msft_part_guid", "")
    if (style == "GPT" or not style) and is_valid_uuid(gpt_guid):
        return gpt_guid.lower()

    part_num = (part_info or {}).get("partition_number", 0) or (wmi_info or {}).get("partition_number", 0)
    disk_sig = (wmi_info or {}).get("signature", 0)
    if disk_sig and part_num:
        mbr_uuid = format_mbr_partuuid(disk_sig, part_num)
        if is_valid_uuid(mbr_uuid):
            return mbr_uuid

    # Last resort: if FAT serial was non-zero on an unrecognized FS tag.
    # Never fall back to 32-bit vol_serial_dw for NTFS: Linux eta-usb-login
    # rejects 16-hex NTFS ID_FS_UUID and strictly expects GPT/MBR PARTUUID.
    if vol_serial_dw and fs_upper != "NTFS":
        fat_uuid = format_win_uuid(vol_serial_dw)
        if is_valid_uuid(fat_uuid):
            return fat_uuid

    return ""


def list_usb_devices_win() -> list[dict]:
    """Detect attached USB drives (including USB SSD/HDD/NVMe enclosures) on Windows.

    Returns a list of dicts (from UsbDevice.to_dict()). Drives with missing
    UUID or read errors are kept in the list with a user-facing `error` field
    so the UI can explain why they cannot be paired (eta-usb-register 3.0.1).
    """
    import psutil

    out: list[dict] = []
    wmi_meta: dict[str, dict] | None = None

    try:
        import win32api  # type: ignore
    except ImportError:
        win32api = None  # type: ignore

    for p in psutil.disk_partitions(all=False):
        try:
            dtype = _drive_type(p.mountpoint)
            letter = _mount_letter(p.mountpoint)

            if dtype == DRIVE_REMOVABLE:
                desc = _query_storage_descriptor(p.mountpoint)
            elif dtype == DRIVE_FIXED:
                sys_drive = _mount_letter(os.environ.get("SystemDrive", "C:"))
                if letter and sys_drive and letter == sys_drive:
                    continue
                desc = _query_storage_descriptor(p.mountpoint)
                if not _is_external_usb_fixed_drive(letter, desc, {}):
                    if wmi_meta is None:
                        wmi_meta = _wmi_disk_metadata_by_letter()
                    if not _is_external_usb_fixed_drive(letter, desc, wmi_meta.get(letter) or {}):
                        continue
            else:
                continue

            if wmi_meta is None:
                wmi_meta = _wmi_disk_metadata_by_letter()
            wmi_info = wmi_meta.get(letter) or {}

            # Double-check system/boot guard even when IOCTL returned USB
            if wmi_info.get("is_system") or wmi_info.get("is_boot"):
                continue

            fstype = _clean_text(p.fstype).upper()
            label = ""
            serial_dw = 0
            fs_from_win = fstype
            read_err = ""

            if win32api is not None:
                try:
                    raw_label, serial_dw, _, _, raw_fs = win32api.GetVolumeInformation(p.mountpoint)
                    label = _clean_text(raw_label)
                    fs_from_win = _clean_text(raw_fs).upper() or fstype
                except Exception as exc:
                    read_err = _clean_text(exc)

            fstype_final = fs_from_win or fstype
            model = desc.get("model") or wmi_info.get("model") or ""
            vendor = desc.get("vendor") or wmi_info.get("manufacturer") or ""
            brand = usb_brand(vendor, model)
            name = (label or model or "USB Bellek")[:120]
            hw_serial = _pick_hardware_serial(desc.get("serial", ""), wmi_info)

            # Disk capacity (prefer physical disk size, fallback to partition size)
            size_bytes = int(wmi_info.get("size_bytes") or 0)
            if size_bytes <= 0:
                try:
                    size_bytes = int(psutil.disk_usage(p.mountpoint).total)
                except Exception:
                    size_bytes = 0

            if fstype_final in ISO_FS_TYPES:
                dev = UsbDevice(
                    device=p.device,
                    mountpoint=p.mountpoint,
                    uuid="",
                    fstype=fstype_final,
                    label=label,
                    brand=brand,
                    model=model,
                    name=name,
                    size_bytes=size_bytes,
                    serial=hw_serial,
                    error="ISO yazdırılmış medya desteklenmez. Standart bir USB bellek kullanın.",
                )
                out.append(dev.to_dict())
                continue

            part_info = _query_partition_info(p.mountpoint)
            part_style = part_info.get("style", "")
            dev_uuid = _resolve_partition_uuid(fstype_final, serial_dw, part_info, wmi_info)

            error = ""
            if not dev_uuid:
                if read_err:
                    error = f"Bu USB bellek okunamadı: {read_err[:240]}"
                else:
                    error = (
                        "USB bellekte geçerli bir dosya sistemi UUID'si bulunamadı. "
                        "Bellek biçimlendirilmemiş olabilir; lütfen biçimlendirip yeniden deneyin."
                    )
            elif size_bytes <= 0:
                error = "USB belleğin kapasitesi okunamadı."

            dev = UsbDevice(
                device=p.device,
                mountpoint=p.mountpoint,
                uuid=dev_uuid,
                fstype=fstype_final,
                label=label or p.device,
                brand=brand,
                model=model,
                name=name,
                size_bytes=size_bytes,
                serial=hw_serial,
                error=error,
                partition_style=part_style,
            )
            out.append(dev.to_dict())
        except Exception as exc:
            # Never hide a faulty USB behind an empty screen (3.0.1 fix)
            detail = _clean_text(exc)[:240] or exc.__class__.__name__
            dev = UsbDevice(
                device=getattr(p, "device", ""),
                mountpoint=getattr(p, "mountpoint", ""),
                uuid="",
                fstype=_clean_text(getattr(p, "fstype", "")).upper(),
                label="",
                brand="",
                model="",
                name="USB Bellek",
                size_bytes=0,
                serial="",
                error=f"Bu USB bellek okunamadı: {detail}",
            )
            out.append(dev.to_dict())
    return out


def preflight(device: dict) -> tuple[bool, str, str]:
    """Validate whether a USB device is ready for ETAP 3.0 EBA pairing.

    Returns (ok, title, message).
    Unlike ETAP 2.x, ETAP 3.0 does not write any file onto the USB drive,
    so read-only checks and FAT32-only restrictions are no longer required
    as long as a valid UUID can be read.
    """
    if not device:
        return False, "USB bellek okunamadı", "USB seçilmedi."

    err = device.get("error") or device.get("blocked_reason") or ""
    if err:
        return False, "USB bellek okunamadı", err

    dev_uuid = str(device.get("uuid") or "").strip().lower()
    if not is_valid_uuid(dev_uuid):
        return (
            False,
            "USB bellek okunamadı",
            "USB bellekte geçerli bir dosya sistemi UUID'si bulunamadı. "
            "Bellek biçimlendirilmemiş olabilir; lütfen biçimlendirip yeniden deneyin.",
        )

    size_bytes = int(device.get("size_bytes") or 0)
    if size_bytes <= 0:
        return False, "USB bellek okunamadı", "USB belleğin kapasitesi okunamadı."

    return True, "", ""
