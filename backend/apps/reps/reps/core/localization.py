"""Identity-document and locale primitives for Pakistan and the UAE (§2.3).

These are pure validators/formatters with no Frappe dependency. They protect
PII fields at the domain boundary and render them in the canonical format the
reference documents use:

* **CNIC** (Pakistan national ID): 13 digits formatted ``xxxxx-xxxxxxx-x``.
* **Emirates ID** (UAE): 15 digits ``784-YYYY-NNNNNNN-C`` with a Luhn check
  digit, validated here.
* **TRN** (UAE VAT registration number): 15 digits.
"""

from __future__ import annotations

import re

SUPPORTED_LOCALES = ("en", "ur", "ar")
RTL_LOCALES = frozenset({"ur", "ar"})


def is_rtl(locale: str) -> bool:
    return locale in RTL_LOCALES


# --------------------------------------------------------------------------
# CNIC — Pakistan (no public checksum; structural validation only)
# --------------------------------------------------------------------------
_CNIC_RE = re.compile(r"^\d{5}-\d{7}-\d$")


def normalize_cnic(value: str) -> str:
    """Strip formatting to the bare 13 digits."""
    return re.sub(r"\D", "", value or "")


def is_valid_cnic(value: str) -> bool:
    digits = normalize_cnic(value)
    if len(digits) != 13:
        return False
    # First digit encodes province/region and is never 0.
    return digits[0] != "0"


def format_cnic(value: str) -> str:
    digits = normalize_cnic(value)
    if len(digits) != 13:
        raise ValueError("CNIC must contain exactly 13 digits")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


# --------------------------------------------------------------------------
# Emirates ID — UAE (Luhn check digit validated)
# --------------------------------------------------------------------------
def normalize_emirates_id(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _luhn_ok(digits: str) -> bool:
    total = 0
    # Right-to-left: double every second digit.
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def is_valid_emirates_id(value: str) -> bool:
    digits = normalize_emirates_id(value)
    if len(digits) != 15 or not digits.startswith("784"):
        return False
    return _luhn_ok(digits)


def format_emirates_id(value: str) -> str:
    digits = normalize_emirates_id(value)
    if len(digits) != 15:
        raise ValueError("Emirates ID must contain exactly 15 digits")
    return f"{digits[:3]}-{digits[3:7]}-{digits[7:14]}-{digits[14]}"


# --------------------------------------------------------------------------
# TRN — UAE VAT registration number
# --------------------------------------------------------------------------
def is_valid_trn(value: str) -> bool:
    digits = re.sub(r"\D", "", value or "")
    return len(digits) == 15


# --------------------------------------------------------------------------
# Phone normalization (Pakistan / UAE) to E.164-ish form for WhatsApp/SMS.
# --------------------------------------------------------------------------
_COUNTRY = {"PK": "92", "AE": "971"}


def normalize_msisdn(value: str, country: str) -> str:
    """Best-effort normalize a local mobile number to ``+<cc><national>``.

    Handles leading ``0`` national prefixes and existing ``00``/``+`` country
    codes. Raises on an unknown country so callers must be explicit.
    """
    cc = _COUNTRY.get(country)
    if cc is None:
        raise ValueError(f"Unsupported country for MSISDN: {country!r}")
    raw = re.sub(r"[^\d+]", "", value or "")
    if raw.startswith("+"):
        return raw
    if raw.startswith("00"):
        return "+" + raw[2:]
    if raw.startswith(cc):
        return "+" + raw
    return "+" + cc + raw.lstrip("0")
