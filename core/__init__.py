"""Core data structures package for RiceRoute."""

from core.graph import IndiaLogisticsGraph, LogisticsEdge, LogisticsNode, RouteMetric, RouteResult, build_default_india_network
from core.inventory_heap import BatchAllocation, BatchRecord, FEFOBatchSelector, InsufficientStockError
from core.queues import OrderQueueManager, QueuedOrder
from core.registry import CoreRegistry, core_registry
from core.status import (
    ALLOWED_TRANSITIONS,
    InvalidStatusTransitionError,
    ShipmentStatus,
    StatusEntry,
    StatusHistoryStack,
    validate_status_transition,
)

__all__ = [
    "IndiaLogisticsGraph",
    "LogisticsEdge",
    "LogisticsNode",
    "RouteMetric",
    "RouteResult",
    "build_default_india_network",
    "BatchAllocation",
    "BatchRecord",
    "FEFOBatchSelector",
    "InsufficientStockError",
    "OrderQueueManager",
    "QueuedOrder",
    "CoreRegistry",
    "core_registry",
    "ALLOWED_TRANSITIONS",
    "InvalidStatusTransitionError",
    "ShipmentStatus",
    "StatusEntry",
    "StatusHistoryStack",
    "validate_status_transition",
]
