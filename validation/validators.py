"""Regex and domain validators for RiceRoute using re.fullmatch."""

from __future__ import annotations

import re
from typing import Optional


class ValidationError(ValueError):
    """Raised when an input value fails regex or domain validation."""

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(f"{field}: {message}")


PATTERNS: dict[str, re.Pattern[str]] = {
    "shipment_id": re.compile(r"SHP-\d{4}-\d{6}"),
    "tracking_number": re.compile(r"TRK[A-Z0-9]{10}"),
    "supplier_id": re.compile(r"SUP-\d{4}"),
    "customer_id": re.compile(r"CUS-\d{4}"),
    "gstin": re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]"),
    "indian_mobile": re.compile(r"(\+91[- ]?)?[6-9]\d{9}"),
    "pin_code": re.compile(r"[1-9]\d{5}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"),
}


def _match_pattern(field: str, value: Optional[str], pattern_key: str, error_hint: str) -> str:
    """Validate that value is a non-empty string matching PATTERNS[pattern_key] via re.fullmatch."""
    if value is None or not isinstance(value, str):
        raise ValidationError(field, f"must be a valid string ({error_hint}).")
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(field, f"is required ({error_hint}).")
    if re.fullmatch(PATTERNS[pattern_key], cleaned) is None:
        raise ValidationError(field, f"invalid format '{cleaned}'. Expected {error_hint}.")
    return cleaned


def validate_shipment_id(value: Optional[str]) -> str:
    """Validate Shipment ID matching SHP-\\d{4}-\\d{6}."""
    return _match_pattern(
        "Shipment ID",
        value,
        "shipment_id",
        "SHP-YYYY-NNNNNN (e.g. SHP-2026-000101)",
    )


def validate_tracking_number(value: Optional[str]) -> str:
    """Validate Tracking Number matching TRK[A-Z0-9]{10}."""
    return _match_pattern(
        "Tracking Number",
        value,
        "tracking_number",
        "TRK followed by 10 uppercase letters/digits (e.g. TRK26IND00101)",
    )


def validate_supplier_id(value: Optional[str]) -> str:
    """Validate Supplier ID matching SUP-\\d{4}."""
    return _match_pattern(
        "Supplier ID",
        value,
        "supplier_id",
        "SUP-NNNN (e.g. SUP-1001)",
    )


def validate_customer_id(value: Optional[str]) -> str:
    """Validate Customer ID matching CUS-\\d{4}."""
    return _match_pattern(
        "Customer ID",
        value,
        "customer_id",
        "CUS-NNNN (e.g. CUS-2001)",
    )


def validate_gstin(value: Optional[str]) -> str:
    """Validate Indian GSTIN matching \\d{2}[A-Z]{5}\\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]."""
    return _match_pattern(
        "GSTIN",
        value,
        "gstin",
        "15-character Indian GSTIN (e.g. 27AABCU9603R1ZM)",
    )


def validate_indian_mobile(value: Optional[str]) -> str:
    """Validate Indian mobile matching (\\+91[- ]?)?[6-9]\\d{9}."""
    return _match_pattern(
        "Mobile Number",
        value,
        "indian_mobile",
        "10 digits starting with 6-9, optionally prefixed with +91 (e.g. +91-9876543210)",
    )


def validate_pin_code(value: Optional[str]) -> str:
    """Validate Indian PIN code matching [1-9]\\d{5}."""
    return _match_pattern(
        "PIN Code",
        value,
        "pin_code",
        "6-digit Indian PIN code not starting with 0 (e.g. 110001)",
    )


def validate_email(value: Optional[str]) -> str:
    """Validate email matching [\\w.+-]+@[\\w-]+(\\.[\\w-]+)+."""
    return _match_pattern(
        "Email",
        value,
        "email",
        "valid email address (e.g. dispatch@ricemill.in)",
    )


def validate_positive_float(field: str, value: float | int | str, allow_zero: bool = False) -> float:
    """Validate a numeric field is positive (or non-negative if allow_zero is True)."""
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(field, "must be a valid number.") from exc
    if allow_zero and num < 0:
        raise ValidationError(field, "cannot be negative.")
    if not allow_zero and num <= 0:
        raise ValidationError(field, "must be greater than zero.")
    return num
