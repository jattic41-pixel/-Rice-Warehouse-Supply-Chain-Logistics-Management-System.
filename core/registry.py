"""Central in-memory logistics state rebuilt from SQLite on startup."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

from core.graph import IndiaLogisticsGraph, build_default_india_network
from core.inventory_heap import FEFOBatchSelector
from core.queues import OrderQueueManager
from core.status import StatusHistoryStack


@dataclass
class CoreRegistry:
    """Holds all live in-memory DSA structures required by RiceRoute."""

    shipments_by_id: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    shipments_by_tracking: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    status_stacks: Dict[str, StatusHistoryStack] = field(default_factory=dict)
    order_queues: OrderQueueManager = field(default_factory=OrderQueueManager)
    fefo_selector: FEFOBatchSelector = field(default_factory=FEFOBatchSelector)
    network_graph: IndiaLogisticsGraph = field(default_factory=build_default_india_network)

    def clear_runtime_indexes(self) -> None:
        """Reset all DB-backed in-memory structures before rebuilding from SQLite."""
        self.shipments_by_id.clear()
        self.shipments_by_tracking.clear()
        self.status_stacks.clear()
        self.order_queues.clear()
        self.fefo_selector.clear()


core_registry = CoreRegistry()
