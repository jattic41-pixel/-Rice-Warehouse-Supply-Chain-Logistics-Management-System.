"""Rebuild in-memory CoreRegistry data structures from SQLite on startup."""

from __future__ import annotations

from sqlalchemy import select

from core import (
    BatchRecord,
    LogisticsNode,
    QueuedOrder,
    ShipmentStatus,
    StatusEntry,
    StatusHistoryStack,
    core_registry,
)
from models import Customer, RiceBatch, Shipment, ShipmentStatusHistory, Warehouse, get_session


def rebuild_core_registry() -> dict[str, int]:
    """Clear and rebuild dict lookups, status stacks, queues, FEFO heaps, and graph nodes from SQLite."""
    core_registry.clear_runtime_indexes()

    with get_session() as session:
        warehouses = session.execute(select(Warehouse)).scalars().all()
        wh_by_id = {w.id: w for w in warehouses}

        # Ensure all DB warehouses exist in the logistics graph
        for wh in warehouses:
            if wh.warehouse_code not in core_registry.network_graph.nodes:
                core_registry.network_graph.add_node(
                    LogisticsNode(
                        node_id=wh.warehouse_code,
                        name=wh.name,
                        city=wh.city,
                        state=wh.state,
                        node_type="warehouse",
                        svg_x=wh.svg_x,
                        svg_y=wh.svg_y,
                    )
                )
                # Connect custom warehouse to Delhi hub as a fallback corridor
                if "HUB-DEL" in core_registry.network_graph.nodes:
                    core_registry.network_graph.add_edge(
                        wh.warehouse_code, "HUB-DEL", 500.0, 9.5, 1800.0, highway="NH-Link"
                    )

        # 1. Rebuild FEFO batch heaps
        batches = session.execute(select(RiceBatch).where(RiceBatch.remaining_kg > 0)).scalars().all()
        for batch in batches:
            wh = wh_by_id.get(batch.warehouse_id)
            if wh is None:
                continue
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

        # 2. Rebuild shipment dict lookups (by shipment_id and tracking_number)
        customers = {c.id: c for c in session.execute(select(Customer)).scalars().all()}
        shipments = session.execute(
            select(Shipment).order_by(Shipment.order_date.asc(), Shipment.id.asc())
        ).scalars().all()

        for shp in shipments:
            wh = wh_by_id.get(shp.warehouse_id)
            cust = customers.get(shp.customer_id)
            payload = {
                "id": shp.id,
                "shipment_id": shp.shipment_id,
                "tracking_number": shp.tracking_number,
                "customer_id": cust.customer_id if cust else "",
                "customer_name": cust.name if cust else "",
                "warehouse_code": wh.warehouse_code if wh else "",
                "warehouse_name": wh.name if wh else "",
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
            core_registry.status_stacks[shp.shipment_id] = StatusHistoryStack()

            # 3. Rebuild normal FIFO deque & express heapq
            if shp.status == ShipmentStatus.QUEUED:
                core_registry.order_queues.enqueue(
                    QueuedOrder(
                        shipment_id=shp.shipment_id,
                        tracking_number=shp.tracking_number,
                        warehouse_code=wh.warehouse_code if wh else "",
                        customer_id=cust.customer_id if cust else "",
                        quantity_kg=shp.quantity_kg,
                        is_express=shp.is_express,
                        priority_rank=shp.priority_rank,
                        queued_at=shp.order_date,
                        status=shp.status,
                    )
                )

        # 4. Rebuild LIFO status history stacks
        history_rows = session.execute(
            select(ShipmentStatusHistory).order_by(
                ShipmentStatusHistory.changed_at.asc(), ShipmentStatusHistory.id.asc()
            )
        ).scalars().all()
        for row in history_rows:
            stack = core_registry.status_stacks.setdefault(row.shipment_id, StatusHistoryStack())
            stack.push(
                StatusEntry(
                    status=row.status,
                    changed_at=row.changed_at,
                    note=row.note,
                    location=row.location,
                )
            )

    express_count, normal_count = core_registry.order_queues.counts()
    return {
        "shipments": len(core_registry.shipments_by_id),
        "express_queued": express_count,
        "normal_queued": normal_count,
        "active_batches": len(batches),
    }
