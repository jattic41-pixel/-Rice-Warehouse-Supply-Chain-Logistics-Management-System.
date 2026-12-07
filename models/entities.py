"""SQLAlchemy ORM models for RiceRoute."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.database import Base


class RiceProduct(Base):
    """Single rice product master record (Rice, measured in kg)."""

    __tablename__ = "rice_product"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    product_code: Mapped[str] = mapped_column(String(32), nullable=False, default="RICE-IND-001")
    name: Mapped[str] = mapped_column(String(64), nullable=False, default="Rice")
    unit: Mapped[str] = mapped_column(String(16), nullable=False, default="kg")
    hsn_code: Mapped[str] = mapped_column(String(16), nullable=False, default="1006")
    standard_price_per_kg_inr: Mapped[float] = mapped_column(Float, nullable=False, default=44.0)
    shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)
    ideal_temp_c: Mapped[float] = mapped_column(Float, nullable=False, default=18.0)
    ideal_humidity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=55.0)
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Standard food-grade Indian Rice stored, tracked, and dispatched solely in kilograms (kg).",
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class Supplier(Base):
    """Indian rice mill supplier."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    mill_name: Mapped[str] = mapped_column(String(128), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    pin_code: Mapped[str] = mapped_column(String(10), nullable=False)
    gstin: Mapped[str] = mapped_column(String(20), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(100), nullable=False)
    mobile: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    batches: Mapped[List["RiceBatch"]] = relationship("RiceBatch", back_populates="supplier")
    delivery_logs: Mapped[List["SupplierDeliveryLog"]] = relationship(
        "SupplierDeliveryLog", back_populates="supplier", cascade="all, delete-orphan"
    )


class Warehouse(Base):
    """Indian rice warehouse silo."""

    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    warehouse_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    pin_code: Mapped[str] = mapped_column(String(10), nullable=False)
    capacity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    current_stock_kg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reorder_level_kg: Mapped[float] = mapped_column(Float, nullable=False, default=10000.0)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False, default=18.5)
    humidity_pct: Mapped[float] = mapped_column(Float, nullable=False, default=55.0)
    svg_x: Mapped[float] = mapped_column(Float, nullable=False, default=350.0)
    svg_y: Mapped[float] = mapped_column(Float, nullable=False, default=450.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    batches: Mapped[List["RiceBatch"]] = relationship(
        "RiceBatch", back_populates="warehouse", cascade="all, delete-orphan"
    )
    shipments: Mapped[List["Shipment"]] = relationship("Shipment", back_populates="warehouse")


class Customer(Base):
    """Indian rice customer (wholesalers, retail chains, distributors)."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    business_type: Mapped[str] = mapped_column(String(64), nullable=False, default="Wholesaler")
    city: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    hub_node_id: Mapped[str] = mapped_column(String(24), nullable=False, default="HUB-DEL")
    pin_code: Mapped[str] = mapped_column(String(10), nullable=False)
    gstin: Mapped[str] = mapped_column(String(20), nullable=False)
    mobile: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    shipments: Mapped[List["Shipment"]] = relationship("Shipment", back_populates="customer")


class RiceBatch(Base):
    """Rice batch inside a warehouse, tracked for FEFO dispatch."""

    __tablename__ = "rice_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(Integer, ForeignKey("warehouses.id"), nullable=False, index=True)
    supplier_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("suppliers.id"), nullable=True)
    milling_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    initial_kg: Mapped[float] = mapped_column(Float, nullable=False)
    remaining_kg: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    warehouse: Mapped["Warehouse"] = relationship("Warehouse", back_populates="batches")
    supplier: Mapped[Optional["Supplier"]] = relationship("Supplier", back_populates="batches")


class StockMovement(Base):
    """Immutable movement ledger for INBOUND, OUTBOUND, TRANSFER_OUT, and TRANSFER_IN."""

    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    movement_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(Integer, ForeignKey("warehouses.id"), nullable=False, index=True)
    counterpart_warehouse_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("warehouses.id"), nullable=True
    )
    supplier_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("suppliers.id"), nullable=True)
    shipment_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    batch_number: Mapped[str] = mapped_column(String(48), nullable=False)
    milling_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, index=True)


class SupplierDeliveryLog(Base):
    """Inbound supplier delivery performance log for supplier scorecards."""

    __tablename__ = "supplier_delivery_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    supplier_id: Mapped[int] = mapped_column(Integer, ForeignKey("suppliers.id"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(Integer, ForeignKey("warehouses.id"), nullable=False)
    expected_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[date] = mapped_column(Date, nullable=False)
    lead_time_days: Mapped[float] = mapped_column(Float, nullable=False)
    ordered_kg: Mapped[float] = mapped_column(Float, nullable=False)
    accepted_kg: Mapped[float] = mapped_column(Float, nullable=False)
    rejected_kg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    supplier: Mapped["Supplier"] = relationship("Supplier", back_populates="delivery_logs")


class Shipment(Base):
    """Rice order and delivery shipment across India."""

    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shipment_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    tracking_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(Integer, ForeignKey("warehouses.id"), nullable=False, index=True)
    destination_hub: Mapped[str] = mapped_column(String(24), nullable=False)
    quantity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    is_express: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    priority_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    route_metric: Mapped[str] = mapped_column(String(16), nullable=False, default="distance")
    route_path: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    route_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    route_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    route_cost_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Placed", index=True)
    order_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, index=True)
    expected_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    batch_allocations_summary: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    notes: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    customer: Mapped["Customer"] = relationship("Customer", back_populates="shipments")
    warehouse: Mapped["Warehouse"] = relationship("Warehouse", back_populates="shipments")
    history_entries: Mapped[List["ShipmentStatusHistory"]] = relationship(
        "ShipmentStatusHistory",
        back_populates="shipment",
        cascade="all, delete-orphan",
        order_by="ShipmentStatusHistory.changed_at, ShipmentStatusHistory.id",
    )


class ShipmentStatusHistory(Base):
    """Persisted status history entries (rebuilt into StatusHistoryStack on startup)."""

    __tablename__ = "shipment_status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shipment_pk: Mapped[int] = mapped_column(Integer, ForeignKey("shipments.id"), nullable=False, index=True)
    shipment_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    location: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    changed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    shipment: Mapped["Shipment"] = relationship("Shipment", back_populates="history_entries")
