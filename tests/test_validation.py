"""Tests for regex and domain validators in validation/validators.py."""

import pytest

from validation import (
    ValidationError,
    validate_customer_id,
    validate_email,
    validate_gstin,
    validate_indian_mobile,
    validate_pin_code,
    validate_positive_float,
    validate_shipment_id,
    validate_supplier_id,
    validate_tracking_number,
)


def test_valid_identifiers():
    assert validate_shipment_id("SHP-2026-000123") == "SHP-2026-000123"
    assert validate_tracking_number("TRK26IND0012A") == "TRK26IND0012A"
    assert validate_supplier_id("SUP-1001") == "SUP-1001"
    assert validate_customer_id("CUS-4042") == "CUS-4042"


@pytest.mark.parametrize(
    "fn,bad_value",
    [
        (validate_shipment_id, "SHP-26-000123"),
        (validate_shipment_id, "SHP-2026-123"),
        (validate_shipment_id, "ORD-2026-000123"),
        (validate_tracking_number, "TRK123"),
        (validate_tracking_number, "TRKabcdefghij"),
        (validate_tracking_number, "ABC1234567890"),
        (validate_supplier_id, "SUP-123"),
        (validate_supplier_id, "CUS-1001"),
        (validate_customer_id, "CUS-12345"),
        (validate_customer_id, "CUST-1234"),
    ],
)
def test_invalid_identifiers(fn, bad_value):
    with pytest.raises(ValidationError):
        fn(bad_value)


def test_valid_indian_business_fields():
    assert validate_gstin("27AABCU9603R1ZM") == "27AABCU9603R1ZM"
    assert validate_indian_mobile("+91-9876543210") == "+91-9876543210"
    assert validate_indian_mobile("+91 8123456789") == "+91 8123456789"
    assert validate_indian_mobile("7011223344") == "7011223344"
    assert validate_pin_code("110001") == "110001"
    assert validate_pin_code("600001") == "600001"
    assert validate_email("dispatch.hub@riceroute-india.in") == "dispatch.hub@riceroute-india.in"


@pytest.mark.parametrize(
    "fn,bad_value",
    [
        (validate_gstin, "27AABCU9603R10M"),  # 14th char must be Z
        (validate_gstin, "27AABCU9603R0ZM"),  # 13th char cannot be 0
        (validate_gstin, "SHORT"),
        (validate_indian_mobile, "5876543210"),  # starts with 5
        (validate_indian_mobile, "+91-987654321"),  # 9 digits
        (validate_indian_mobile, "+1-9876543210"),
        (validate_pin_code, "010001"),  # starts with 0
        (validate_pin_code, "11001"),  # 5 digits
        (validate_email, "bad-email"),
        (validate_email, "user@localhost"),
    ],
)
def test_invalid_indian_business_fields(fn, bad_value):
    with pytest.raises(ValidationError):
        fn(bad_value)


def test_positive_float_validation():
    assert validate_positive_float("Quantity", "250.5") == 250.5
    assert validate_positive_float("Stock", 0, allow_zero=True) == 0.0
    with pytest.raises(ValidationError):
        validate_positive_float("Quantity", 0)
    with pytest.raises(ValidationError):
        validate_positive_float("Quantity", -10, allow_zero=True)
