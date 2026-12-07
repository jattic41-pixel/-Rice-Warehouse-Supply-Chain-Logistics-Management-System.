"""Normal FIFO queue (deque) and Express priority queue (heapq with FIFO tie-breaking)."""

from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Deque, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class QueuedOrder:
    """Represents a queued rice shipment awaiting warehouse fulfillment."""

    shipment_id: str
    tracking_number: str
    warehouse_code: str
    customer_id: str
    quantity_kg: float
    is_express: bool
    priority_rank: int  # 0 = Critical Express, 1 = Express, 5 = Normal
    queued_at: datetime
    status: str = "Queued"


class OrderQueueManager:
    """Manages normal orders in a FIFO deque and express orders in a min-heap with FIFO tie-breaking."""

    def __init__(self) -> None:
        self._normal_queue: Deque[QueuedOrder] = deque()
        self._express_heap: List[Tuple[int, int, str]] = []
        self._seq_counter: int = 0
        self._items_by_id: Dict[str, QueuedOrder] = {}

    def enqueue(self, order: QueuedOrder) -> None:
        """Add an order to either the express min-heap or normal FIFO deque."""
        if order.shipment_id in self._items_by_id:
            self.remove(order.shipment_id)
        self._items_by_id[order.shipment_id] = order
        if order.is_express:
            self._seq_counter += 1
            heapq.heappush(
                self._express_heap,
                (order.priority_rank, self._seq_counter, order.shipment_id),
            )
        else:
            self._normal_queue.append(order)

    def dequeue_next(self) -> Optional[QueuedOrder]:
        """Pop the next order to process: express heap first, then normal FIFO deque."""
        express = self.dequeue_express()
        if express is not None:
            return express
        return self.dequeue_normal()

    def dequeue_express(self) -> Optional[QueuedOrder]:
        """Pop the highest-priority (and earliest on ties) active express order."""
        while self._express_heap:
            _, _, shipment_id = heapq.heappop(self._express_heap)
            item = self._items_by_id.get(shipment_id)
            if item is not None and item.is_express:
                del self._items_by_id[shipment_id]
                return item
        return None

    def dequeue_normal(self) -> Optional[QueuedOrder]:
        """Pop the oldest active normal order from the FIFO deque."""
        while self._normal_queue:
            candidate = self._normal_queue.popleft()
            item = self._items_by_id.get(candidate.shipment_id)
            if item is not None and not item.is_express:
                del self._items_by_id[candidate.shipment_id]
                return item
        return None

    def remove(self, shipment_id: str) -> bool:
        """Remove a shipment from active queues (lazy removal from heap/deque)."""
        return self._items_by_id.pop(shipment_id, None) is not None

    def list_express(self) -> List[QueuedOrder]:
        """Return active express orders ordered by (priority_rank, sequence)."""
        ordered_entries = sorted(
            entry for entry in self._express_heap
            if entry[2] in self._items_by_id and self._items_by_id[entry[2]].is_express
        )
        return [self._items_by_id[entry[2]] for entry in ordered_entries]

    def list_normal(self) -> List[QueuedOrder]:
        """Return active normal orders in FIFO order."""
        seen: set[str] = set()
        result: List[QueuedOrder] = []
        for item in self._normal_queue:
            if item.shipment_id in self._items_by_id and item.shipment_id not in seen:
                current = self._items_by_id[item.shipment_id]
                if not current.is_express:
                    result.append(current)
                    seen.add(item.shipment_id)
        return result

    def clear(self) -> None:
        """Clear both queues."""
        self._normal_queue.clear()
        self._express_heap.clear()
        self._items_by_id.clear()
        self._seq_counter = 0

    def counts(self) -> Tuple[int, int]:
        """Return (express_count, normal_count)."""
        return len(self.list_express()), len(self.list_normal())
