"""Tests for core data structures: queues, FEFO heap, graph (Dijkstra + BFS), and status stack."""

from datetime import date, datetime, timedelta

import pytest

from core import (
    BatchRecord,
    FEFOBatchSelector,
    InsufficientStockError,
    InvalidStatusTransitionError,
    OrderQueueManager,
    QueuedOrder,
    ShipmentStatus,
    StatusEntry,
    StatusHistoryStack,
    build_default_india_network,
    validate_status_transition,
)


def test_order_queues_express_and_fifo_tie_breaking():
    mgr = OrderQueueManager()
    base = datetime(2026, 10, 1, 9, 0, 0)

    # Enqueue normal orders first
    mgr.enqueue(QueuedOrder("SHP-2026-000001", "TRK0000000001", "WH-LDH", "CUS-1001", 500, False, 5, base))
    mgr.enqueue(QueuedOrder("SHP-2026-000002", "TRK0000000002", "WH-LDH", "CUS-1002", 400, False, 5, base + timedelta(minutes=1)))

    # Enqueue express orders with equal priority_rank=1; must follow FIFO tie-breaking
    mgr.enqueue(QueuedOrder("SHP-2026-000003", "TRK0000000003", "WH-KRN", "CUS-1003", 300, True, 1, base + timedelta(minutes=2)))
    mgr.enqueue(QueuedOrder("SHP-2026-000004", "TRK0000000004", "WH-KRN", "CUS-1004", 200, True, 1, base + timedelta(minutes=3)))
    # Higher priority (rank 0) express order added later should come out first
    mgr.enqueue(QueuedOrder("SHP-2026-000005", "TRK0000000005", "WH-RPR", "CUS-1005", 150, True, 0, base + timedelta(minutes=4)))

    assert mgr.counts() == (3, 2)
    assert mgr.dequeue_next().shipment_id == "SHP-2026-000005"
    assert mgr.dequeue_next().shipment_id == "SHP-2026-000003"
    assert mgr.dequeue_next().shipment_id == "SHP-2026-000004"
    # Now normal FIFO order
    assert mgr.dequeue_next().shipment_id == "SHP-2026-000001"
    assert mgr.dequeue_next().shipment_id == "SHP-2026-000002"
    assert mgr.dequeue_next() is None


def test_fefo_batch_selection_and_negative_stock_prevention():
    fefo = FEFOBatchSelector()
    fefo.add_batch(BatchRecord(1, "B-LATE", "WH-LDH", date(2026, 8, 1), date(2027, 6, 1), 500.0))
    fefo.add_batch(BatchRecord(2, "B-EARLY", "WH-LDH", date(2026, 7, 1), date(2027, 1, 15), 300.0))
    fefo.add_batch(BatchRecord(3, "B-EXPIRED", "WH-LDH", date(2025, 1, 1), date(2026, 9, 1), 400.0))

    as_of = date(2026, 10, 1)
    assert fefo.available_stock_kg("WH-LDH", as_of=as_of) == 800.0
    assert fefo.peek_earliest("WH-LDH", as_of=as_of).batch_number == "B-EARLY"

    allocs = fefo.allocate("WH-LDH", 450.0, as_of=as_of)
    assert [(a.batch_number, a.allocated_kg) for a in allocs] == [
        ("B-EARLY", 300.0),
        ("B-LATE", 150.0),
    ]
    assert fefo.available_stock_kg("WH-LDH", as_of=as_of) == 350.0

    with pytest.raises(InsufficientStockError):
        fefo.allocate("WH-LDH", 400.0, as_of=as_of)


def test_india_graph_dijkstra_and_bfs():
    graph = build_default_india_network()

    shortest = graph.dijkstra("WH-LDH", "HUB-BOM", metric="distance")
    fastest = graph.dijkstra("WH-LDH", "HUB-BOM", metric="time")
    cheapest = graph.dijkstra("WH-LDH", "HUB-BOM", metric="cost")

    assert shortest.found and fastest.found and cheapest.found
    assert shortest.path[0] == "WH-LDH" and shortest.path[-1] == "HUB-BOM"
    assert shortest.total_distance_km <= fastest.total_distance_km
    assert fastest.total_hours <= cheapest.total_hours
    assert cheapest.total_cost_per_ton_inr <= shortest.total_cost_per_ton_inr

    reachable_1_hop = dict(graph.bfs_reachable("WH-LDH", max_hops=1))
    assert reachable_1_hop == {"WH-LDH": 0, "WH-KRN": 1, "HUB-JAI": 1}

    all_reachable = dict(graph.bfs_reachable("WH-LDH"))
    assert len(all_reachable) == len(graph.nodes)


def test_status_transitions_and_stack():
    validate_status_transition(ShipmentStatus.PLACED, ShipmentStatus.QUEUED)
    validate_status_transition(ShipmentStatus.QUEUED, ShipmentStatus.PICKED)
    validate_status_transition(ShipmentStatus.SHIPPED, ShipmentStatus.IN_TRANSIT)
    validate_status_transition(ShipmentStatus.IN_TRANSIT, ShipmentStatus.DELIVERED)

    with pytest.raises(InvalidStatusTransitionError):
        validate_status_transition(ShipmentStatus.PLACED, ShipmentStatus.DELIVERED)
    with pytest.raises(InvalidStatusTransitionError):
        validate_status_transition(ShipmentStatus.DELIVERED, ShipmentStatus.CANCELLED)
    with pytest.raises(InvalidStatusTransitionError):
        validate_status_transition(ShipmentStatus.PACKED, ShipmentStatus.PACKED)

    stack = StatusHistoryStack()
    t0 = datetime(2026, 10, 1, 10, 0)
    stack.push(StatusEntry(ShipmentStatus.PLACED, t0, "Order created"))
    stack.push(StatusEntry(ShipmentStatus.QUEUED, t0 + timedelta(hours=1), "Queued"))
    assert stack.peek().status == ShipmentStatus.QUEUED
    assert len(stack) == 2
    assert [e.status for e in stack.to_list()] == ["Placed", "Queued"]
