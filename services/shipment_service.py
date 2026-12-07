"""Shipment lifecycle, queue dispatch, Dijkstra route assignment, and tracking services."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import or_, select

from core import (
    QueuedOrder,
    RouteMetric,
    ShipmentStatus,
    StatusEntry,
    StatusHistoryStack,
    core_registry,
    validate_status_transition,
)
from models import Customer, Shipment, ShipmentStatusHistory, Warehouse, get_session
from services.inventory_service import record_outbound_dispatch
from validation import ValidationError, validate_positive_float, validate_shipment_id, validate_tracking_number


def _sync_shipment_in_memory(shp: Shipment, wh: Warehouse, cust: Customer) -> Dict[str, Any]:
    """Update dict indexes in core_registry for a shipment."""
    payload = {
        "id": shp.id,
        "shipment_id": shp.shipment_id,
        "tracking_number": shp.tracking_number,
        "customer_id": cust.customer_id,
        "customer_name": cust.name,
        "warehouse_code": wh.warehouse_code,
        "warehouse_name": wh.name,
        "destination_hub": shp.destination_hub,
        "quantity_kg": shp.quantity_kg,
        "is_express": shp.is_express,
        "priority_rank": shp.priority_rank,
        "route_metric": shp.route_metric,
        "route_path": shp.route_path,
        "route_distance_km": shp.route_distance_km,
        "route_hours": shp.route_hours,
        "route_cost_inr": shp.route_cost_inr,
        "status": shp.status,
        "order_date": shp.order_date,
        "expected_date": shp.expected_date,
        "actual_date": shp.actual_date,
        "batch_allocations_summary": shp.batch_allocations_summary,
        "notes": shp.notes,
    }
    core_registry.shipments_by_id[shp.shipment_id] = payload
    core_registry.shipments_by_tracking[shp.tracking_number] = payload
    return payload


def create_shipment(
    *,
    shipment_id: str,
    tracking_number: str,
    customer_id: str,
    warehouse_code: str,
    destination_hub: Optional[str] = None,
    quantity_kg: float,
    is_express: bool = False,
    route_metric: RouteMetric = "distance",
    expected_date: Optional[date] = None,
    auto_queue: bool = True,
    notes: str = "",
) -> Dict[str, Any]:
    """Create a new rice order/shipment, compute Dijkstra route, and register in CoreRegistry."""
    sid = validate_shipment_id(shipment_id)
    trk = validate_tracking_number(tracking_number)
    qty = validate_positive_float("Quantity (kg)", quantity_kg)
    metric: RouteMetric = route_metric if route_metric in ("distance", "time", "cost") else "distance"

    with get_session() as session:
        if session.execute(select(Shipment).where(Shipment.shipment_id == sid)).scalar_one_or_none():
            raise ValidationError("Shipment ID", f"{sid} already exists.")
        if session.execute(select(Shipment).where(Shipment.tracking_number == trk)).scalar_one_or_none():
            raise ValidationError("Tracking Number", f"{trk} already exists.")

        cust = session.execute(
            select(Customer).where(Customer.customer_id == customer_id.strip().upper())
        ).scalar_one_or_none()
        if cust is None:
            raise ValidationError("Customer", f"Customer '{customer_id}' not found.")

        wh = session.execute(
            select(Warehouse).where(Warehouse.warehouse_code == warehouse_code.strip().upper())
        ).scalar_one_or_none()
        if wh is None:
            raise ValidationError("Warehouse", f"Warehouse '{warehouse_code}' not found.")

        dest = (destination_hub or cust.hub_node_id).strip().upper()
        route = core_registry.network_graph.dijkstra(wh.warehouse_code, dest, metric=metric)
        if not route.found:
            raise ValidationError("Route", f"No logistics path found from {wh.warehouse_code} to {dest}.")

        now = datetime.now()
        est_days = max(1, int(round(route.total_hours / 8.0)) + (1 if not is_express else 0))
        exp_date = expected_date or (now.date() + timedelta(days=est_days))
        cost_inr = round((qty / 1000.0) * route.total_cost_per_ton_inr, 2)

        shp = Shipment(
            shipment_id=sid,
            tracking_number=trk,
            customer_id=cust.id,
            warehouse_id=wh.id,
            destination_hub=dest,
            quantity_kg=qty,
            is_express=bool(is_express),
            priority_rank=1 if is_express else 5,
            route_metric=metric,
            route_path=" -> ".join(route.path),
            route_distance_km=route.total_distance_km,
            route_hours=route.total_hours,
            route_cost_inr=cost_inr,
            status=ShipmentStatus.PLACED,
            order_date=now,
            expected_date=exp_date,
            actual_date=None,
            batch_allocations_summary="",
            notes=notes.strip(),
        )
        session.add(shp)
        session.flush()

        stack = StatusHistoryStack()
        placed_entry = ShipmentStatusHistory(
            shipment_pk=shp.id,
            shipment_id=sid,
            status=ShipmentStatus.PLACED,
            location=f"{wh.city}, {wh.state}",
            note="Rice order placed",
            changed_at=now,
        )
        session.add(placed_entry)
        stack.push(StatusEntry(ShipmentStatus.PLACED, now, "Rice order placed", f"{wh.city}, {wh.state}"))

        if auto_queue:
            q_time = now + timedelta(seconds=1)
            shp.status = ShipmentStatus.QUEUED
            queued_entry = ShipmentStatusHistory(
                shipment_pk=shp.id,
                shipment_id=sid,
                status=ShipmentStatus.QUEUED,
                location=f"{wh.city}, {wh.state}",
                note="Added to Express Heap" if is_express else "Added to Normal FIFO Queue",
                changed_at=q_time,
            )
            session.add(queued_entry)
            stack.push(
                StatusEntry(
                    ShipmentStatus.QUEUED,
                    q_time,
                    "Added to Express Heap" if is_express else "Added to Normal FIFO Queue",
                    f"{wh.city}, {wh.state}",
                )
            )
            core_registry.order_queues.enqueue(
                QueuedOrder(
                    shipment_id=sid,
                    tracking_number=trk,
                    warehouse_code=wh.warehouse_code,
                    customer_id=cust.customer_id,
                    quantity_kg=qty,
                    is_express=bool(is_express),
                    priority_rank=1 if is_express else 5,
                    queued_at=q_time,
                    status=ShipmentStatus.QUEUED,
                )
            )

        session.flush()
        core_registry.status_stacks[sid] = stack
        return _sync_shipment_in_memory(shp, wh, cust)


def transition_shipment_status(
    shipment_id: str,
    next_status: str,
    *,
    note: str = "",
    location: str = "",
    actual_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Validate and apply a shipment status transition, running FEFO dispatch when Picked."""
    sid = validate_shipment_id(shipment_id)
    target = next_status.strip()

    with get_session() as session:
        shp = session.execute(select(Shipment).where(Shipment.shipment_id == sid)).scalar_one_or_none()
        if shp is None:
            raise ValidationError("Shipment ID", f"{sid} not found.")

        validate_status_transition(shp.status, target)
        wh = session.get(Warehouse, shp.warehouse_id)
        cust = session.get(Customer, shp.customer_id)
        assert wh is not None and cust is not None

        # Allocate rice stock via FEFO when entering Picked (if not yet allocated)
        if target == ShipmentStatus.PICKED and not shp.batch_allocations_summary:
            allocations = record_outbound_dispatch(
                warehouse_code=wh.warehouse_code,
                quantity_kg=shp.quantity_kg,
                shipment_id=shp.shipment_id,
                note=f"FEFO pick for {shp.shipment_id} ({cust.name})",
            )
            shp.batch_allocations_summary = "; ".join(
                f"{a.batch_number} ({a.allocated_kg:.0f} kg, exp {a.expiry_date.isoformat()})"
                for a in allocations
            )

        previous_status = shp.status
        shp.status = target
        now = datetime.now()

        if target == ShipmentStatus.DELIVERED:
            shp.actual_date = actual_date or date.today()

        loc = location.strip() or (
            f"{cust.city}, {cust.state}" if target == ShipmentStatus.DELIVERED else f"{wh.city}, {wh.state}"
        )
        hist_note = note.strip() or f"Status updated from {previous_status} to {target}"
        session.add(
            ShipmentStatusHistory(
                shipment_pk=shp.id,
                shipment_id=shp.shipment_id,
                status=target,
                location=loc,
                note=hist_note,
                changed_at=now,
            )
        )

        session.flush()

        # Sync in-memory queue & LIFO stack
        if previous_status == ShipmentStatus.QUEUED and target != ShipmentStatus.QUEUED:
            core_registry.order_queues.remove(sid)
        elif target == ShipmentStatus.QUEUED:
            core_registry.order_queues.enqueue(
                QueuedOrder(
                    shipment_id=shp.shipment_id,
                    tracking_number=shp.tracking_number,
                    warehouse_code=wh.warehouse_code,
                    customer_id=cust.customer_id,
                    quantity_kg=shp.quantity_kg,
                    is_express=shp.is_express,
                    priority_rank=shp.priority_rank,
                    queued_at=now,
                    status=ShipmentStatus.QUEUED,
                )
            )

        stack = core_registry.status_stacks.setdefault(sid, StatusHistoryStack())
        stack.push(StatusEntry(target, now, hist_note, loc))
        return _sync_shipment_in_memory(shp, wh, cust)


def process_next_queued_order() -> Optional[Dict[str, Any]]:
    """Pop the next queued order (Express heap first, then Normal FIFO) and pick it via FEFO."""
    next_item = core_registry.order_queues.dequeue_next()
    if next_item is None:
        return None
    try:
        return transition_shipment_status(
            next_item.shipment_id,
            ShipmentStatus.PICKED,
            note=f"Auto-picked from {'Express Heap' if next_item.is_express else 'Normal FIFO Queue'}",
        )
    except Exception:
        # Re-enqueue if FEFO failed (e.g., insufficient stock) so order isn't lost
        core_registry.order_queues.enqueue(next_item)
        raise


def update_shipment_details(
    shipment_id: str,
    *,
    quantity_kg: float,
    is_express: bool,
    route_metric: RouteMetric,
    expected_date: date,
    notes: str = "",
) -> Dict[str, Any]:
    """Edit editable metadata of an existing shipment (before picking)."""
    sid = validate_shipment_id(shipment_id)
    qty = validate_positive_float("Quantity (kg)", quantity_kg)

    with get_session() as session:
        shp = session.execute(select(Shipment).where(Shipment.shipment_id == sid)).scalar_one_or_none()
        if shp is None:
            raise ValidationError("Shipment ID", f"{sid} not found.")
        wh = session.get(Warehouse, shp.warehouse_id)
        cust = session.get(Customer, shp.customer_id)
        assert wh is not None and cust is not None

        if shp.batch_allocations_summary and abs(qty - shp.quantity_kg) > 1e-6:
            raise ValidationError(
                "Quantity (kg)",
                "Cannot change rice quantity after FEFO batches have already been picked.",
            )

        route = core_registry.network_graph.dijkstra(wh.warehouse_code, shp.destination_hub, metric=route_metric)
        shp.quantity_kg = qty
        shp.is_express = bool(is_express)
        shp.priority_rank = 1 if is_express else 5
        shp.route_metric = route_metric
        if route.found:
            shp.route_path = " -> ".join(route.path)
            shp.route_distance_km = route.total_distance_km
            shp.route_hours = route.total_hours
            shp.route_cost_inr = round((qty / 1000.0) * route.total_cost_per_ton_inr, 2)
        shp.expected_date = expected_date
        shp.notes = notes.strip()
        session.flush()

        if shp.status == ShipmentStatus.QUEUED:
            core_registry.order_queues.enqueue(
                QueuedOrder(
                    shipment_id=shp.shipment_id,
                    tracking_number=shp.tracking_number,
                    warehouse_code=wh.warehouse_code,
                    customer_id=cust.customer_id,
                    quantity_kg=shp.quantity_kg,
                    is_express=shp.is_express,
                    priority_rank=shp.priority_rank,
                    queued_at=shp.order_date,
                    status=shp.status,
                )
            )
        return _sync_shipment_in_memory(shp, wh, cust)


def delete_shipment(shipment_id: str) -> None:
    """Delete a shipment if it has not yet consumed FEFO stock (or is Placed/Queued/Cancelled)."""
    sid = validate_shipment_id(shipment_id)
    with get_session() as session:
        shp = session.execute(select(Shipment).where(Shipment.shipment_id == sid)).scalar_one_or_none()
        if shp is None:
            raise ValidationError("Shipment ID", f"{sid} not found.")
        if shp.batch_allocations_summary and shp.status not in (ShipmentStatus.CANCELLED,):
            raise ValidationError(
                "Shipment",
                f"Cannot delete {sid} after stock batches were picked. Cancel or retain for audit trail.",
            )
        trk = shp.tracking_number
        session.delete(shp)

    core_registry.order_queues.remove(sid)
    core_registry.shipments_by_id.pop(sid, None)
    core_registry.shipments_by_tracking.pop(trk, None)
    core_registry.status_stacks.pop(sid, None)


def lookup_by_tracking(tracking_number: str) -> Optional[Dict[str, Any]]:
    """O(1) dict lookup by tracking number, returning shipment + stack history."""
    trk = validate_tracking_number(tracking_number)
    data = core_registry.shipments_by_tracking.get(trk)
    if data is None:
        return None
    stack = core_registry.status_stacks.get(data["shipment_id"], StatusHistoryStack())
    return {
        **data,
        "history": stack.to_list(),
    }


def lookup_by_shipment_id(shipment_id: str) -> Optional[Dict[str, Any]]:
    """O(1) dict lookup by shipment ID, returning shipment + stack history."""
    sid = validate_shipment_id(shipment_id)
    data = core_registry.shipments_by_id.get(sid)
    if data is None:
        return None
    stack = core_registry.status_stacks.get(sid, StatusHistoryStack())
    return {
        **data,
        "history": stack.to_list(),
    }


def list_shipments(
    search: str = "",
    status_filter: str = "ALL",
    limit: int = 400,
) -> List[Dict[str, Any]]:
    """List shipments from DB/registry with optional search and status filter."""
    with get_session() as session:
        warehouses = {w.id: w for w in session.execute(select(Warehouse)).scalars().all()}
        customers = {c.id: c for c in session.execute(select(Customer)).scalars().all()}

        stmt = select(Shipment).order_by(Shipment.order_date.desc(), Shipment.id.desc())
        if status_filter and status_filter != "ALL":
            stmt = stmt.where(Shipment.status == status_filter)
        q = search.strip()
        if q:
            like = f"%{q}%"
            matching_cids = [
                c.id for c in customers.values() if q.lower() in c.name.lower() or q.lower() in c.city.lower()
            ]
            conditions = [
                Shipment.shipment_id.ilike(like),
                Shipment.tracking_number.ilike(like),
                Shipment.destination_hub.ilike(like),
            ]
            if matching_cids:
                conditions.append(Shipment.customer_id.in_(matching_cids))
            stmt = stmt.where(or_(*conditions))
        stmt = stmt.limit(limit)
        rows = session.execute(stmt).scalars().all()
        result: List[Dict[str, Any]] = []
        for shp in rows:
            wh = warehouses.get(shp.warehouse_id)
            cust = customers.get(shp.customer_id)
            result.append(
                {
                    "id": shp.id,
                    "shipment_id": shp.shipment_id,
                    "tracking_number": shp.tracking_number,
                    "customer_id": cust.customer_id if cust else "",
                    "customer_name": cust.name if cust else "",
                    "customer_city": cust.city if cust else "",
                    "warehouse_code": wh.warehouse_code if wh else "",
                    "warehouse_name": wh.name if wh else "",
                    "destination_hub": shp.destination_hub,
                    "quantity_kg": shp.quantity_kg,
                    "is_express": shp.is_express,
                    "route_metric": shp.route_metric,
                    "route_path": shp.route_path,
                    "route_distance_km": shp.route_distance_km,
                    "route_hours": shp.route_hours,
                    "route_cost_inr": shp.route_cost_inr,
                    "status": shp.status,
                    "order_date": shp.order_date,
                    "expected_date": shp.expected_date,
                    "actual_date": shp.actual_date,
                    "batch_allocations_summary": shp.batch_allocations_summary,
                    "notes": shp.notes,
                }
            )
        return result


def next_generated_identifiers() -> tuple[str, str]:
    """Generate next valid SHP-YYYY-NNNNNN and TRK[A-Z0-9]{10}."""
    year = date.today().year
    max_seq = 0
    for sid in core_registry.shipments_by_id:
        parts = sid.split("-")
        if len(parts) == 3 and parts[2].isdigit():
            max_seq = max(max_seq, int(parts[2]))
    seq = max_seq + 1
    shipment_id = f"SHP-{year}-{seq:06d}"
    tracking = f"TRK{year % 100:02d}IND{seq:05d}"
    return shipment_id, tracking
