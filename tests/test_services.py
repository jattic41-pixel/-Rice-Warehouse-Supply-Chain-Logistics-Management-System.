"""Integration tests for RiceRoute services: stock/capacity rules, FEFO, transfers, status transitions, and startup rebuild."""

from datetime import date, timedelta

import pytest

from core import InsufficientStockError, InvalidStatusTransitionError, ShipmentStatus, core_registry
from models import configure_database, init_db
from models.database import DEFAULT_DB_PATH
from services import (
    CapacityExceededError,
    create_customer,
    create_shipment,
    create_supplier,
    create_warehouse,
    get_inventory_alerts,
    get_or_create_rice_product,
    lookup_by_shipment_id,
    lookup_by_tracking,
    process_next_queued_order,
    rebuild_core_registry,
    record_inbound_rice,
    record_outbound_dispatch,
    transfer_between_warehouses,
    transition_shipment_status,
)


@pytest.fixture()
def isolated_db(tmp_path):
    """Provide an isolated SQLite DB per test and restore default DB afterward."""
    db_file = tmp_path / "test_riceroute.db"
    configure_database(f"sqlite:///{db_file}")
    init_db()
    core_registry.clear_runtime_indexes()

    get_or_create_rice_product()
    create_supplier(
        supplier_id="SUP-9001",
        mill_name="Test Punjab Mill",
        city="Ludhiana",
        state="Punjab",
        pin_code="141001",
        gstin="03AABCT1234F1Z5",
        contact_person="Tester",
        mobile="+91-9876543210",
        email="mill@testrice.in",
    )
    create_warehouse(
        warehouse_code="WH-LDH",
        name="Ludhiana Test Silo",
        city="Ludhiana",
        state="Punjab",
        pin_code="141003",
        capacity_kg=1000.0,
        reorder_level_kg=300.0,
        temperature_c=18.0,
        humidity_pct=55.0,
    )
    create_warehouse(
        warehouse_code="WH-KRN",
        name="Karnal Test Silo",
        city="Karnal",
        state="Haryana",
        pin_code="132001",
        capacity_kg=800.0,
        reorder_level_kg=200.0,
        temperature_c=18.5,
        humidity_pct=54.0,
    )
    create_customer(
        customer_id="CUS-9001",
        name="Delhi Grain Mart",
        business_type="Wholesaler",
        city="New Delhi",
        state="Delhi",
        hub_node_id="HUB-DEL",
        pin_code="110001",
        gstin="07AABCD1234E1Z2",
        mobile="+91-9811122334",
        email="buyer@delhigrain.in",
    )
    yield db_file
    configure_database(f"sqlite:///{DEFAULT_DB_PATH}")
    core_registry.clear_runtime_indexes()


def test_capacity_and_negative_stock_rules(isolated_db):
    today = date.today()
    # Inbound within capacity succeeds
    record_inbound_rice(
        warehouse_code="WH-LDH",
        supplier_id="SUP-9001",
        batch_number="BCH-T-001",
        milling_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=20),
        quantity_kg=600.0,
    )
    # Inbound exceeding remaining capacity (1000 - 600 = 400) fails
    with pytest.raises(CapacityExceededError):
        record_inbound_rice(
            warehouse_code="WH-LDH",
            supplier_id="SUP-9001",
            batch_number="BCH-T-002",
            milling_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=90),
            quantity_kg=500.0,
        )

    # Dispatch more than current stock fails
    with pytest.raises(InsufficientStockError):
        record_outbound_dispatch(warehouse_code="WH-LDH", quantity_kg=700.0)


def test_fefo_dispatch_and_warehouse_transfer(isolated_db):
    today = date.today()
    record_inbound_rice(
        warehouse_code="WH-LDH",
        supplier_id="SUP-9001",
        batch_number="BCH-LATER",
        milling_date=today - timedelta(days=5),
        expiry_date=today + timedelta(days=180),
        quantity_kg=400.0,
    )
    record_inbound_rice(
        warehouse_code="WH-LDH",
        supplier_id="SUP-9001",
        batch_number="BCH-SOONER",
        milling_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=15),
        quantity_kg=300.0,
    )

    alerts = get_inventory_alerts(near_expiry_days=30)
    assert any(b["batch_number"] == "BCH-SOONER" for b in alerts["near_expiry"])

    # Transfer 350 kg from WH-LDH to WH-KRN -> must take all 300 of BCH-SOONER + 50 of BCH-LATER
    allocs = transfer_between_warehouses(
        source_warehouse_code="WH-LDH",
        dest_warehouse_code="WH-KRN",
        quantity_kg=350.0,
    )
    assert [(a.batch_number, a.allocated_kg) for a in allocs] == [
        ("BCH-SOONER", 300.0),
        ("BCH-LATER", 50.0),
    ]


def test_shipment_lifecycle_queue_and_rebuild(isolated_db):
    today = date.today()
    record_inbound_rice(
        warehouse_code="WH-LDH",
        supplier_id="SUP-9001",
        batch_number="BCH-S-001",
        milling_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=120),
        quantity_kg=900.0,
    )

    # Normal order first, express order second
    create_shipment(
        shipment_id="SHP-2026-000010",
        tracking_number="TRK26TST00010",
        customer_id="CUS-9001",
        warehouse_code="WH-LDH",
        quantity_kg=200.0,
        is_express=False,
    )
    create_shipment(
        shipment_id="SHP-2026-000011",
        tracking_number="TRK26TST00011",
        customer_id="CUS-9001",
        warehouse_code="WH-LDH",
        quantity_kg=150.0,
        is_express=True,
    )

    # Clear in-memory structures and rebuild from SQLite
    summary = rebuild_core_registry()
    assert summary["shipments"] == 2
    assert summary["express_queued"] == 1
    assert summary["normal_queued"] == 1

    # Express order must dequeue first and allocate FEFO batch when transitioning Queued -> Picked
    picked = process_next_queued_order()
    assert picked is not None
    assert picked["shipment_id"] == "SHP-2026-000011"
    assert picked["status"] == ShipmentStatus.PICKED
    assert "BCH-S-001" in picked["batch_allocations_summary"]

    # Invalid jump Picked -> Delivered must raise
    with pytest.raises(InvalidStatusTransitionError):
        transition_shipment_status("SHP-2026-000011", ShipmentStatus.DELIVERED)

    # Valid progression Picked -> Packed -> Shipped -> In Transit -> Delivered
    transition_shipment_status("SHP-2026-000011", ShipmentStatus.PACKED)
    transition_shipment_status("SHP-2026-000011", ShipmentStatus.SHIPPED)
    transition_shipment_status("SHP-2026-000011", ShipmentStatus.IN_TRANSIT)
    delivered = transition_shipment_status("SHP-2026-000011", ShipmentStatus.DELIVERED)
    assert delivered["status"] == ShipmentStatus.DELIVERED
    assert delivered["actual_date"] is not None

    # Dict lookup by tracking number and stack history verification
    tracked = lookup_by_tracking("TRK26TST00011")
    assert tracked is not None
    assert [h.status for h in tracked["history"]] == [
        "Placed",
        "Queued",
        "Picked",
        "Packed",
        "Shipped",
        "In Transit",
        "Delivered",
    ]
    assert lookup_by_shipment_id("SHP-2026-000010") is not None
