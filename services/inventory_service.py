"""Inventory, batch FEFO, warehouse transfer, and ledger services."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from core import BatchAllocation, BatchRecord, InsufficientStockError, core_registry
from models import RiceBatch, RiceProduct, StockMovement, Supplier, SupplierDeliveryLog, Warehouse, get_session
from validation import ValidationError, validate_positive_float


class CapacityExceededError(ValueError):
    """Raised when an inbound receipt or transfer would exceed warehouse capacity."""


def record_inbound_rice(
    *,
    warehouse_code: str,
    supplier_id: str,
    batch_number: str,
    milling_date: date,
    expiry_date: date,
    quantity_kg: float,
    rejected_kg: float = 0.0,
    expected_date: Optional[date] = None,
    actual_date: Optional[date] = None,
    note: str = "",
) -> RiceBatch:
    """Receive rice into a warehouse from an Indian rice mill, enforcing capacity limits."""
    qty = validate_positive_float("Quantity (kg)", quantity_kg)
    rej = validate_positive_float("Rejected (kg)", rejected_kg, allow_zero=True)
    bnum = batch_number.strip().upper()
    if not bnum:
        raise ValidationError("Batch Number", "cannot be empty.")
    if expiry_date <= milling_date:
        raise ValidationError("Expiry Date", "must be strictly after the milling date.")

    with get_session() as session:
        wh = session.execute(
            select(Warehouse).where(Warehouse.warehouse_code == warehouse_code.strip().upper())
        ).scalar_one_or_none()
        if wh is None:
            raise ValidationError("Warehouse", f"'{warehouse_code}' not found.")

        sup = session.execute(
            select(Supplier).where(Supplier.supplier_id == supplier_id.strip().upper())
        ).scalar_one_or_none()
        if sup is None:
            raise ValidationError("Supplier", f"'{supplier_id}' not found.")

        if wh.current_stock_kg + qty > wh.capacity_kg + 1e-6:
            available_space = max(0.0, wh.capacity_kg - wh.current_stock_kg)
            raise CapacityExceededError(
                f"Inbound {qty:,.1f} kg exceeds capacity of {wh.name} ({wh.warehouse_code}). "
                f"Available space: {available_space:,.1f} kg (Capacity: {wh.capacity_kg:,.1f} kg)."
            )

        dup = session.execute(select(RiceBatch).where(RiceBatch.batch_number == bnum)).scalar_one_or_none()
        if dup is not None:
            raise ValidationError("Batch Number", f"Batch '{bnum}' already exists.")

        now = datetime.now()
        batch = RiceBatch(
            batch_number=bnum,
            warehouse_id=wh.id,
            supplier_id=sup.id,
            milling_date=milling_date,
            expiry_date=expiry_date,
            initial_kg=qty,
            remaining_kg=qty,
            created_at=now,
        )
        session.add(batch)
        wh.current_stock_kg = round(wh.current_stock_kg + qty, 3)
        wh.updated_at = now

        movement = StockMovement(
            movement_type="INBOUND",
            warehouse_id=wh.id,
            supplier_id=sup.id,
            batch_number=bnum,
            milling_date=milling_date,
            expiry_date=expiry_date,
            quantity_kg=qty,
            note=note.strip() or f"Inbound rice from {sup.mill_name}",
            created_at=now,
        )
        session.add(movement)

        act = actual_date or date.today()
        exp = expected_date or act
        lead_days = max(1.0, float((act - milling_date).days))
        session.add(
            SupplierDeliveryLog(
                supplier_id=sup.id,
                warehouse_id=wh.id,
                expected_date=exp,
                actual_date=act,
                lead_time_days=lead_days,
                ordered_kg=round(qty + rej, 3),
                accepted_kg=qty,
                rejected_kg=rej,
                created_at=now,
            )
        )

        session.flush()
        session.refresh(batch)
        core_registry.fefo_selector.add_batch(
            BatchRecord(
                batch_id=batch.id,
                batch_number=batch.batch_number,
                warehouse_code=wh.warehouse_code,
                milling_date=batch.milling_date,
                expiry_date=batch.expiry_date,
                remaining_kg=batch.remaining_kg,
            )
        )
        session.expunge(batch)
        return batch


def record_outbound_dispatch(
    *,
    warehouse_code: str,
    quantity_kg: float,
    shipment_id: Optional[str] = None,
    note: str = "",
    as_of: Optional[date] = None,
) -> List[BatchAllocation]:
    """Dispatch rice from a warehouse using FEFO (earliest-expiring batch first)."""
    qty = validate_positive_float("Quantity (kg)", quantity_kg)
    check_date = as_of or date.today()

    with get_session() as session:
        wh = session.execute(
            select(Warehouse).where(Warehouse.warehouse_code == warehouse_code.strip().upper())
        ).scalar_one_or_none()
        if wh is None:
            raise ValidationError("Warehouse", f"'{warehouse_code}' not found.")

        if wh.current_stock_kg + 1e-6 < qty:
            raise InsufficientStockError(
                f"Warehouse {wh.warehouse_code} has {wh.current_stock_kg:,.1f} kg stock; "
                f"cannot dispatch {qty:,.1f} kg (negative stock not allowed)."
            )

        # Allocate via FEFO heap
        allocations = core_registry.fefo_selector.allocate(wh.warehouse_code, qty, as_of=check_date)
        now = datetime.now()

        for alloc in allocations:
            db_batch = session.get(RiceBatch, alloc.batch_id)
            if db_batch is None or db_batch.remaining_kg + 1e-6 < alloc.allocated_kg:
                raise InsufficientStockError(f"Batch {alloc.batch_number} out of sync or depleted.")
            db_batch.remaining_kg = round(max(0.0, db_batch.remaining_kg - alloc.allocated_kg), 3)
            session.add(
                StockMovement(
                    movement_type="OUTBOUND",
                    warehouse_id=wh.id,
                    shipment_id=shipment_id,
                    batch_number=db_batch.batch_number,
                    milling_date=db_batch.milling_date,
                    expiry_date=db_batch.expiry_date,
                    quantity_kg=alloc.allocated_kg,
                    note=note.strip() or (f"Dispatched for {shipment_id}" if shipment_id else "Outbound dispatch"),
                    created_at=now,
                )
            )

        wh.current_stock_kg = round(max(0.0, wh.current_stock_kg - qty), 3)
        wh.updated_at = now
        return allocations


def transfer_between_warehouses(
    *,
    source_warehouse_code: str,
    dest_warehouse_code: str,
    quantity_kg: float,
    note: str = "",
    as_of: Optional[date] = None,
) -> List[BatchAllocation]:
    """Transfer rice between two warehouses using FEFO on source and capacity check on destination."""
    src_code = source_warehouse_code.strip().upper()
    dst_code = dest_warehouse_code.strip().upper()
    if src_code == dst_code:
        raise ValidationError("Transfer", "Source and destination warehouses must be different.")
    qty = validate_positive_float("Transfer Quantity (kg)", quantity_kg)
    check_date = as_of or date.today()

    with get_session() as session:
        src = session.execute(select(Warehouse).where(Warehouse.warehouse_code == src_code)).scalar_one_or_none()
        dst = session.execute(select(Warehouse).where(Warehouse.warehouse_code == dst_code)).scalar_one_or_none()
        if src is None:
            raise ValidationError("Source Warehouse", f"'{src_code}' not found.")
        if dst is None:
            raise ValidationError("Destination Warehouse", f"'{dst_code}' not found.")

        if dst.current_stock_kg + qty > dst.capacity_kg + 1e-6:
            avail = max(0.0, dst.capacity_kg - dst.current_stock_kg)
            raise CapacityExceededError(
                f"Transfer of {qty:,.1f} kg exceeds {dst.name} capacity. Available space: {avail:,.1f} kg."
            )

        allocations = core_registry.fefo_selector.allocate(src.warehouse_code, qty, as_of=check_date)
        now = datetime.now()
        stamp = now.strftime("%H%M%S")

        for idx, alloc in enumerate(allocations, start=1):
            src_batch = session.get(RiceBatch, alloc.batch_id)
            if src_batch is None:
                raise InsufficientStockError(f"Source batch {alloc.batch_number} missing.")
            src_batch.remaining_kg = round(max(0.0, src_batch.remaining_kg - alloc.allocated_kg), 3)

            session.add(
                StockMovement(
                    movement_type="TRANSFER_OUT",
                    warehouse_id=src.id,
                    counterpart_warehouse_id=dst.id,
                    batch_number=src_batch.batch_number,
                    milling_date=src_batch.milling_date,
                    expiry_date=src_batch.expiry_date,
                    quantity_kg=alloc.allocated_kg,
                    note=note.strip() or f"Transfer to {dst.warehouse_code}",
                    created_at=now,
                )
            )

            transfer_batch_num = f"{src_batch.batch_number}-T{dst.warehouse_code[-3:]}{stamp}{idx}"
            new_batch = RiceBatch(
                batch_number=transfer_batch_num,
                warehouse_id=dst.id,
                supplier_id=src_batch.supplier_id,
                milling_date=src_batch.milling_date,
                expiry_date=src_batch.expiry_date,
                initial_kg=alloc.allocated_kg,
                remaining_kg=alloc.allocated_kg,
                created_at=now,
            )
            session.add(new_batch)
            session.flush()
            core_registry.fefo_selector.add_batch(
                BatchRecord(
                    batch_id=new_batch.id,
                    batch_number=new_batch.batch_number,
                    warehouse_code=dst.warehouse_code,
                    milling_date=new_batch.milling_date,
                    expiry_date=new_batch.expiry_date,
                    remaining_kg=new_batch.remaining_kg,
                )
            )

            session.add(
                StockMovement(
                    movement_type="TRANSFER_IN",
                    warehouse_id=dst.id,
                    counterpart_warehouse_id=src.id,
                    batch_number=new_batch.batch_number,
                    milling_date=new_batch.milling_date,
                    expiry_date=new_batch.expiry_date,
                    quantity_kg=alloc.allocated_kg,
                    note=note.strip() or f"Transfer from {src.warehouse_code}",
                    created_at=now,
                )
            )

        src.current_stock_kg = round(max(0.0, src.current_stock_kg - qty), 3)
        src.updated_at = now
        dst.current_stock_kg = round(dst.current_stock_kg + qty, 3)
        dst.updated_at = now
        return allocations


def list_batches(warehouse_code: Optional[str] = None, include_empty: bool = False) -> List[Dict[str, Any]]:
    """List rice batches sorted by expiry date (FEFO order)."""
    with get_session() as session:
        warehouses = {w.id: w for w in session.execute(select(Warehouse)).scalars().all()}
        suppliers = {s.id: s for s in session.execute(select(Supplier)).scalars().all()}
        stmt = select(RiceBatch).order_by(RiceBatch.expiry_date.asc(), RiceBatch.milling_date.asc())
        if not include_empty:
            stmt = stmt.where(RiceBatch.remaining_kg > 0)
        if warehouse_code:
            wh = next((w for w in warehouses.values() if w.warehouse_code == warehouse_code), None)
            if wh is not None:
                stmt = stmt.where(RiceBatch.warehouse_id == wh.id)
        rows = session.execute(stmt).scalars().all()
        today = date.today()
        result: List[Dict[str, Any]] = []
        for b in rows:
            wh = warehouses.get(b.warehouse_id)
            sup = suppliers.get(b.supplier_id) if b.supplier_id else None
            days_left = (b.expiry_date - today).days
            result.append(
                {
                    "id": b.id,
                    "batch_number": b.batch_number,
                    "warehouse_code": wh.warehouse_code if wh else "",
                    "warehouse_name": wh.name if wh else "",
                    "supplier_name": sup.mill_name if sup else "Transfer",
                    "milling_date": b.milling_date,
                    "expiry_date": b.expiry_date,
                    "initial_kg": b.initial_kg,
                    "remaining_kg": b.remaining_kg,
                    "days_to_expiry": days_left,
                    "is_expired": days_left < 0,
                    "is_near_expiry": 0 <= days_left <= 30,
                }
            )
        return result


def list_movements(
    warehouse_code: Optional[str] = None,
    movement_type: Optional[str] = None,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    """Return recent stock movement ledger entries."""
    with get_session() as session:
        warehouses = {w.id: w for w in session.execute(select(Warehouse)).scalars().all()}
        suppliers = {s.id: s for s in session.execute(select(Supplier)).scalars().all()}
        stmt = select(StockMovement).order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        if warehouse_code:
            wh = next((w for w in warehouses.values() if w.warehouse_code == warehouse_code), None)
            if wh is not None:
                stmt = stmt.where(StockMovement.warehouse_id == wh.id)
        if movement_type and movement_type != "ALL":
            stmt = stmt.where(StockMovement.movement_type == movement_type)
        stmt = stmt.limit(limit)
        rows = session.execute(stmt).scalars().all()
        result: List[Dict[str, Any]] = []
        for m in rows:
            wh = warehouses.get(m.warehouse_id)
            cwh = warehouses.get(m.counterpart_warehouse_id) if m.counterpart_warehouse_id else None
            sup = suppliers.get(m.supplier_id) if m.supplier_id else None
            result.append(
                {
                    "id": m.id,
                    "movement_type": m.movement_type,
                    "warehouse_code": wh.warehouse_code if wh else "",
                    "warehouse_name": wh.name if wh else "",
                    "counterpart": cwh.warehouse_code if cwh else (sup.mill_name if sup else "-"),
                    "shipment_id": m.shipment_id or "-",
                    "batch_number": m.batch_number,
                    "milling_date": m.milling_date,
                    "expiry_date": m.expiry_date,
                    "quantity_kg": m.quantity_kg,
                    "note": m.note,
                    "created_at": m.created_at,
                }
            )
        return result


def get_inventory_alerts(near_expiry_days: int = 30, as_of: Optional[date] = None) -> Dict[str, List[Dict[str, Any]]]:
    """Compute low-stock, near-expiry, expired, and storage condition alerts."""
    today = as_of or date.today()
    cutoff = today + timedelta(days=near_expiry_days)

    with get_session() as session:
        warehouses = session.execute(select(Warehouse).order_by(Warehouse.warehouse_code)).scalars().all()
        product = session.get(RiceProduct, 1)
        ideal_temp = product.ideal_temp_c if product else 18.0
        ideal_hum = product.ideal_humidity_pct if product else 55.0

        low_stock: List[Dict[str, Any]] = []
        storage_alerts: List[Dict[str, Any]] = []
        wh_map = {w.id: w for w in warehouses}

        for w in warehouses:
            if w.current_stock_kg <= w.reorder_level_kg:
                low_stock.append(
                    {
                        "warehouse_code": w.warehouse_code,
                        "name": w.name,
                        "current_stock_kg": w.current_stock_kg,
                        "reorder_level_kg": w.reorder_level_kg,
                        "capacity_kg": w.capacity_kg,
                    }
                )
            if abs(w.temperature_c - ideal_temp) > 6.0 or abs(w.humidity_pct - ideal_hum) > 12.0:
                storage_alerts.append(
                    {
                        "warehouse_code": w.warehouse_code,
                        "name": w.name,
                        "temperature_c": w.temperature_c,
                        "humidity_pct": w.humidity_pct,
                        "ideal_temp_c": ideal_temp,
                        "ideal_humidity_pct": ideal_hum,
                    }
                )

        batches = session.execute(
            select(RiceBatch).where(RiceBatch.remaining_kg > 0).order_by(RiceBatch.expiry_date.asc())
        ).scalars().all()
        near_expiry: List[Dict[str, Any]] = []
        expired: List[Dict[str, Any]] = []
        for b in batches:
            wh = wh_map.get(b.warehouse_id)
            days_left = (b.expiry_date - today).days
            item = {
                "batch_number": b.batch_number,
                "warehouse_code": wh.warehouse_code if wh else "",
                "warehouse_name": wh.name if wh else "",
                "remaining_kg": b.remaining_kg,
                "expiry_date": b.expiry_date,
                "days_to_expiry": days_left,
            }
            if b.expiry_date < today:
                expired.append(item)
            elif b.expiry_date <= cutoff:
                near_expiry.append(item)

        return {
            "low_stock": low_stock,
            "near_expiry": near_expiry,
            "expired": expired,
            "storage_alerts": storage_alerts,
        }
