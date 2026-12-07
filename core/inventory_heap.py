"""First-Expiry-First-Out (FEFO) batch selection using heapq."""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Tuple


@dataclass
class BatchRecord:
    """In-memory representation of a rice stock batch inside a warehouse."""

    batch_id: int
    batch_number: str
    warehouse_code: str
    milling_date: date
    expiry_date: date
    remaining_kg: float


@dataclass(frozen=True)
class BatchAllocation:
    """Result of allocating rice from a specific batch under FEFO."""

    batch_id: int
    batch_number: str
    warehouse_code: str
    allocated_kg: float
    expiry_date: date


class InsufficientStockError(ValueError):
    """Raised when a warehouse lacks enough non-expired rice stock to fulfill a dispatch."""


class FEFOBatchSelector:
    """Maintains per-warehouse min-heaps keyed by (expiry_date, milling_date, batch_number)."""

    def __init__(self) -> None:
        self._heaps: Dict[str, List[Tuple[date, date, str, int]]] = {}
        self._batches: Dict[int, BatchRecord] = {}

    def clear(self) -> None:
        """Reset all heaps and batch records."""
        self._heaps.clear()
        self._batches.clear()

    def add_batch(self, batch: BatchRecord) -> None:
        """Register or update a rice batch in the FEFO heap."""
        if batch.remaining_kg < 0:
            raise ValueError(f"Batch {batch.batch_number} cannot have negative stock ({batch.remaining_kg} kg).")
        self._batches[batch.batch_id] = BatchRecord(
            batch_id=batch.batch_id,
            batch_number=batch.batch_number,
            warehouse_code=batch.warehouse_code,
            milling_date=batch.milling_date,
            expiry_date=batch.expiry_date,
            remaining_kg=float(batch.remaining_kg),
        )
        if batch.remaining_kg > 0:
            heap = self._heaps.setdefault(batch.warehouse_code, [])
            heapq.heappush(
                heap,
                (batch.expiry_date, batch.milling_date, batch.batch_number, batch.batch_id),
            )

    def available_stock_kg(self, warehouse_code: str, as_of: Optional[date] = None) -> float:
        """Return total available (non-expired if as_of provided) rice kg in the warehouse."""
        total = 0.0
        for batch in self._batches.values():
            if batch.warehouse_code == warehouse_code and batch.remaining_kg > 0:
                if as_of is None or batch.expiry_date >= as_of:
                    total += batch.remaining_kg
        return round(total, 3)

    def peek_earliest(self, warehouse_code: str, as_of: Optional[date] = None) -> Optional[BatchRecord]:
        """Return the earliest-expiring active batch in a warehouse without consuming it."""
        heap = self._heaps.get(warehouse_code, [])
        temp: List[Tuple[date, date, str, int]] = []
        chosen: Optional[BatchRecord] = None
        while heap:
            entry = heapq.heappop(heap)
            batch = self._batches.get(entry[3])
            if batch is None or batch.remaining_kg <= 0:
                continue
            if as_of is not None and batch.expiry_date < as_of:
                temp.append(entry)
                continue
            chosen = batch
            temp.append(entry)
            break
        for entry in temp:
            heapq.heappush(heap, entry)
        return chosen

    def list_batches_fefo(self, warehouse_code: str) -> List[BatchRecord]:
        """Return all batches with remaining_kg > 0 sorted in FEFO order."""
        items = [
            b for b in self._batches.values()
            if b.warehouse_code == warehouse_code and b.remaining_kg > 0
        ]
        items.sort(key=lambda b: (b.expiry_date, b.milling_date, b.batch_number))
        return items

    def allocate(
        self,
        warehouse_code: str,
        required_kg: float,
        as_of: Optional[date] = None,
    ) -> List[BatchAllocation]:
        """Allocate required_kg of rice starting from the earliest-expiring eligible batch."""
        if required_kg <= 0:
            raise ValueError("Allocation quantity must be positive.")

        available = self.available_stock_kg(warehouse_code, as_of=as_of)
        if available + 1e-6 < required_kg:
            raise InsufficientStockError(
                f"Warehouse {warehouse_code} has {available:.2f} kg eligible rice stock, "
                f"cannot dispatch {required_kg:.2f} kg."
            )

        heap = self._heaps.get(warehouse_code, [])
        remaining_needed = float(required_kg)
        allocations: List[BatchAllocation] = []
        skipped_expired: List[Tuple[date, date, str, int]] = []

        while remaining_needed > 1e-6 and heap:
            entry = heapq.heappop(heap)
            batch = self._batches.get(entry[3])
            if batch is None or batch.remaining_kg <= 0:
                continue
            if as_of is not None and batch.expiry_date < as_of:
                skipped_expired.append(entry)
                continue

            take = min(batch.remaining_kg, remaining_needed)
            batch.remaining_kg = round(batch.remaining_kg - take, 3)
            remaining_needed = round(remaining_needed - take, 3)
            allocations.append(
                BatchAllocation(
                    batch_id=batch.batch_id,
                    batch_number=batch.batch_number,
                    warehouse_code=warehouse_code,
                    allocated_kg=round(take, 3),
                    expiry_date=batch.expiry_date,
                )
            )
            if batch.remaining_kg > 0:
                heapq.heappush(heap, entry)

        for entry in skipped_expired:
            heapq.heappush(heap, entry)

        if remaining_needed > 1e-6:
            raise InsufficientStockError(
                f"Could not complete FEFO allocation of {required_kg:.2f} kg in {warehouse_code}."
            )
        return allocations
