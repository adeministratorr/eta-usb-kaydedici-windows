"""USB drive verification against the ETAP 3.0 / eta-usb-login 0.6.1 backend.

Upstream parity reference:
- eta-usb-login 0.6.1 (src/register_api.py, src/service.py)

On ETAP 3.0 interactive boards, no `.credentials` file is read from the USB.
When a USB is plugged into a board, `eta-usb-login` sends:
    POST https://usb-register.eba.gov.tr/api/usb-login
    {"uuid": "<uuid>", "usb_serial": "<iSerial>"}

This module reproduces the exact board-side lookup so teachers can verify on
Windows whether their USB key is properly registered and will unlock a board.
Legacy `.credentials` reading helpers (SafeUnpickler, read_credentials_file)
are retained for backward compatibility and diagnostic notices.
"""

from __future__ import annotations

import binascii
import io
import json
import os
import pickle
import time
from urllib.parse import urlsplit

import requests

import usb_manager_win

# Fixed server configuration (mirrors eta-usb-login 0.6.1 register_api.py)
DEFAULT_API_URL = "https://usb-register.eba.gov.tr"
API_TIMEOUT = 6.0
API_RETRIES = 2
API_RETRY_DELAY = 1.0

CREDENTIALS_NAME = ".credentials"
MAX_CREDENTIALS_SIZE = 256 * 1024


class ApiError(RuntimeError):
    """Typed error matching eta-usb-login register_api.ApiError."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


class SafeUnpickler(pickle.Unpickler):
    """Restricted unpickler retained for legacy .credentials inspection."""

    def find_class(self, module, name):
        if module == "builtins" and name in {"dict", "list", "str", "int", "float", "bool", "tuple"}:
            return getattr(__builtins__, name)
        raise pickle.UnpicklingError("global '%s.%s' is forbidden" % (module, name))


def read_credentials_file(path: str):
    """Read legacy ETAP 2.x .credentials file. Returns (dict|None, error_msg|None)."""
    try:
        if os.path.getsize(path) > MAX_CREDENTIALS_SIZE:
            return None, "Dosya anormal derecede büyük, açılmadı."
        with open(path, "rb") as f:
            ctx = f.read(MAX_CREDENTIALS_SIZE + 1)
    except FileNotFoundError:
        return None, "Bu USB'de eski sürüm .credentials dosyası yok."
    except Exception as e:
        return None, f"Dosya okunamadı: {e}"
    try:
        loaded = SafeUnpickler(io.BytesIO(ctx)).load()
        loaded = binascii.unhexlify(loaded)
        data = json.loads(loaded.decode("utf-8"))
    except Exception:
        return None, "Dosya bozuk veya bu uygulamayla oluşturulmamış."
    if not isinstance(data, dict):
        return None, "Dosya bozuk veya bu uygulamayla oluşturulmamış."
    return data, None


def get_api_base_url() -> str:
    """Return base API URL (respects REGISTER_URL env var if set)."""
    base = usb_manager_win.get_register_base_url()
    parts = urlsplit(base)
    if parts.scheme in ("http", "https") and parts.netloc:
        return f"{parts.scheme}://{parts.netloc}"
    return DEFAULT_API_URL


def lookup_usb(
    uuid: str,
    usb_serial: str | None = None,
    timeout: float = API_TIMEOUT,
    retries: int = API_RETRIES,
    retry_delay: float = API_RETRY_DELAY,
    session=None,
    api_url: str | None = None,
) -> dict:
    """Query the ETAP 3.0 backend (/api/usb-login) for a USB UUID and iSerial.

    Exact contract of eta-usb-login 0.6.1 `register_api.lookup_usb()`.
    """
    base = (api_url or get_api_base_url()).rstrip("/")
    parts = urlsplit(base)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ApiError("not_configured")

    url = base + "/api/usb-login"
    body = {"uuid": str(uuid).strip().lower()}
    if usb_serial:
        body["usb_serial"] = str(usb_serial).strip()[:256]

    last_error = None
    attempts = max(1, int(retries))

    for attempt in range(attempts):
        try:
            if session is not None:
                response = session.post(
                    url,
                    json=body,
                    headers={"Accept": "application/json"},
                    timeout=timeout,
                )
            else:
                response = requests.post(
                    url,
                    json=body,
                    headers={"Accept": "application/json"},
                    timeout=timeout,
                    verify=True,
                )
        except Exception as exc:
            last_error = exc
            if attempt + 1 < attempts:
                if retry_delay > 0:
                    time.sleep(retry_delay)
                continue
            raise ApiError("network", str(exc)) from exc

        if response.status_code in (401, 403):
            raise ApiError("unauthorized", f"HTTP {response.status_code}")
        if response.status_code >= 500:
            last_error = f"HTTP {response.status_code}"
            if attempt + 1 < attempts:
                if retry_delay > 0:
                    time.sleep(retry_delay)
                continue
            raise ApiError("server", last_error)
        if response.status_code != 200:
            raise ApiError("server", f"HTTP {response.status_code}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise ApiError("invalid_response", str(exc)) from exc

        if not isinstance(payload, dict) or "registered" not in payload:
            raise ApiError("invalid_response")
        return payload

    raise ApiError("network", str(last_error or ""))


def check_eba_record(uuid: str, usb_serial: str = "", timeout: float = API_TIMEOUT, session=None):
    """Check whether (uuid, usb_serial) is registered on ETAP 3.0 backend.

    Returns tuple: (status, message, user_dict|None)
      status: True (registered), False (not registered / mismatch / server error),
              None (network unreachable -> offline skipped).
    """
    try:
        res = lookup_usb(
            uuid=uuid,
            usb_serial=usb_serial or None,
            timeout=timeout,
            session=session,
        )
    except ApiError as exc:
        if exc.code == "network":
            return None, "EBA'ya ulaşılamadı, sunucu kontrolü atlandı.", None
        if exc.code == "unauthorized":
            return False, "USB kayıt servisi kimlik doğrulaması başarısız oldu.", None
        if exc.code == "invalid_response":
            return False, "USB kayıt servisinden geçersiz yanıt alındı.", None
        return False, f"USB kayıt servisi hata döndürdü ({exc.detail or exc.code}).", None

    if res.get("registered"):
        person = res.get("user")
        if not isinstance(person, dict):
            return False, "USB kayıt servisinden eksik kullanıcı bilgisi döndü.", None
        return True, "EBA USB kaydı doğrulandı.", person

    reason = str(res.get("reason") or "not_registered").strip().lower()
    if reason == "serial_mismatch":
        return (
            False,
            "USB seri numarası eşleşmiyor (serial_mismatch). Bu bellek başka bir USB'nin klonu olabilir veya yeniden eşleştirilmesi gerekir.",
            None,
        )
    return (
        False,
        "Bu USB bellek EBA'da kayıtlı değil. 'EBA ile Eşleştir' düğmesiyle kaydedin.",
        None,
    )


def _owner_from_person(person: dict, dev_uuid: str, hw_serial: str) -> dict:
    eba_id = str(person.get("uid") or "").strip()
    masked = (eba_id[:3] + "***" + eba_id[-3:]) if len(eba_id) > 6 else ("***" if eba_id else "-")
    display = str(person.get("uname") or person.get("display_name") or "").strip() or "EBA Kullanıcısı"
    role = str(person.get("role") or "").strip()
    institution = str(person.get("institution_name") or "").strip()
    return {
        "name": display,
        "username": role or display,
        "role": role,
        "institution": institution,
        "usb_uuid": dev_uuid,
        "usb_serial": hw_serial or "—",
        "eba_id_masked": masked,
    }


def verify_flash(device: dict, check_server: bool = True, session=None) -> dict:
    """Verify whether a USB drive will unlock an ETAP 3.0 interactive board.

    Returns:
      {
        "ok": bool,
        "owner": dict | None,
        "checks": list[tuple[str, bool | str, str]],  # status: True, False, "warn", "skipped"
      }
    """
    checks = []
    if not device:
        return {
            "ok": False,
            "owner": None,
            "checks": [("USB bağlı", False, "USB bellek seçilmedi veya bağlı değil.")],
        }

    err = device.get("error") or device.get("blocked_reason") or ""
    if err:
        return {
            "ok": False,
            "owner": None,
            "checks": [("USB durumu", False, err)],
        }

    dev_uuid = str(device.get("uuid") or "").strip().lower()
    if not usb_manager_win.is_valid_uuid(dev_uuid):
        return {
            "ok": False,
            "owner": None,
            "checks": [
                (
                    "Bölüm UUID",
                    False,
                    "USB bellekte geçerli bir UUID bulunamadı. Belleği biçimlendirip tekrar deneyin.",
                )
            ],
        }
    checks.append(("Bölüm UUID", True, f"Geçerli UUID okundu ({dev_uuid})."))

    hw_serial = str(device.get("serial") or "").strip()
    if hw_serial:
        checks.append(("Donanım Seri No (iSerial)", True, f"Okundu ({hw_serial})."))
    else:
        checks.append(
            (
                "Donanım Seri No (iSerial)",
                "warn",
                "Bu USB bellekte donanım seri numarası (iSerial) bulunamadı; tahta yalnızca UUID ile doğrulayacaktır.",
            )
        )

    part_style = str(device.get("partition_style") or "").upper()
    if part_style == "RAW":
        checks.append(
            (
                "Bölüm Tablosu",
                "warn",
                "Disk bölümsüz (superfloppy) görünüyor. ETAP tahtaları yalnızca bölümlendirilmiş (MBR/GPT) USB bellekleri algılar.",
            )
        )

    # Informational check if legacy 2.x .credentials file still exists on root
    mp = str(device.get("mountpoint") or "")
    if mp and os.path.isdir(mp):
        legacy_cred = os.path.join(mp, CREDENTIALS_NAME)
        if os.path.exists(legacy_cred):
            checks.append(
                (
                    "Eski kayıt dosyası",
                    "warn",
                    "Eski ETAP 2.x sürümünden kalma '.credentials' dosyası bulundu. Yeni ETAP 3.0 sisteminde bu dosya kullanılmaz.",
                )
            )

    owner = None
    if check_server:
        status, msg, person = check_eba_record(dev_uuid, hw_serial, session=session)
        if status is True:
            checks.append(("EBA kaydı", True, msg))
            if isinstance(person, dict):
                owner = _owner_from_person(person, dev_uuid, hw_serial)
        elif status is False:
            checks.append(("EBA kaydı", False, msg))
        else:
            checks.append(("EBA kaydı", "skipped", msg))

    ok = all(c[1] in (True, "warn", "skipped") for c in checks)
    return {"ok": ok, "owner": owner, "checks": checks}
