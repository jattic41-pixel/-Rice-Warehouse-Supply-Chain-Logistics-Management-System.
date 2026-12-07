"""Master data CRUD services for RiceProduct, Suppliers, Warehouses, and Customers."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import or_, select

from core import LogisticsNode, core_registry
from models import Customer, RiceProduct, Shipment, StockMovement, Supplier, Warehouse, get_session
from validation import (
    ValidationError,
    validate_customer_id,
    validate_email,
    validate_gstin,
    validate_indian_mobile,
    validate_pin_code,
    validate_positive_float,
    validate_supplier_id,
)


# ---------------------------------------------------------------------------
# Single Rice Product Record
# ---------------------------------------------------------------------------
def get_or_create_rice_product() -> RiceProduct:
    """Fetch the single Rice product record, creating default if missing."""
    with get_session() as session:
        product = session.get(RiceProduct, 1)
        if product is None:
            product = RiceProduct(id=1)
            session.add(product)
            session.flush()
            session.refresh(product)
        session.expunge(product)
        return product


def update_rice_product(
    *,
    product_code: str,
    hsn_code: str,
    standard_price_per_kg_inr: float,
    shelf_life_days: int,
    ideal_temp_c: float,
    ideal_humidity_pct: float,
    description: str,
) -> RiceProduct:
    """Update the single Rice product record (always remains Rice in kg)."""
    price = validate_positive_float("Standard Price (INR/kg)", standard_price_per_kg_inr)
    if int(shelf_life_days) <= 0:
        raise ValidationError("Shelf Life (days)", "must be greater than zero.")
    if not (0.0 <= float(ideal_humidity_pct) <= 100.0):
        raise ValidationError("Ideal Humidity (%)", "must be between 0 and 100.")
    if not product_code.strip():
        raise ValidationError("Product Code", "cannot be empty.")

    with get_session() as session:
        product = session.get(RiceProduct, 1)
        if product is None:
            product = RiceProduct(id=1)
            session.add(product)
        product.product_code = product_code.strip().upper()
        product.name = "Rice"
        product.unit = "kg"
        product.hsn_code = hsn_code.strip() or "1006"
        product.standard_price_per_kg_inr = round(price, 2)
        product.shelf_life_days = int(shelf_life_days)
        product.ideal_temp_c = round(float(ideal_temp_c), 1)
        product.ideal_humidity_pct = round(float(ideal_humidity_pct), 1)
        product.description = description.strip() or product.description
        product.updated_at = datetime.now()
        session.flush()
        session.refresh(product)
        session.expunge(product)
        return product


# ---------------------------------------------------------------------------
# Suppliers (Rice Mills)
# ---------------------------------------------------------------------------
def list_suppliers(search: str = "") -> List[Supplier]:
    """Return all suppliers optionally filtered by search text."""
    with get_session() as session:
        stmt = select(Supplier).order_by(Supplier.supplier_id.asc())
        q = search.strip()
        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    Supplier.supplier_id.ilike(like),
                    Supplier.mill_name.ilike(like),
                    Supplier.city.ilike(like),
                    Supplier.state.ilike(like),
                    Supplier.gstin.ilike(like),
                )
            )
        rows = session.execute(stmt).scalars().all()
        for r in rows:
            session.expunge(r)
        return list(rows)


def create_supplier(
    *,
    supplier_id: str,
    mill_name: str,
    city: str,
    state: str,
    pin_code: str,
    gstin: str,
    contact_person: str,
    mobile: str,
    email: str,
) -> Supplier:
    """Create a validated Indian rice mill supplier."""
    sid = validate_supplier_id(supplier_id)
    pin = validate_pin_code(pin_code)
    gst = validate_gstin(gstin)
    mob = validate_indian_mobile(mobile)
    eml = validate_email(email)
    if not mill_name.strip() or not city.strip() or not state.strip():
        raise ValidationError("Mill / Location", "Mill name, city, and state are required.")

    with get_session() as session:
        exists = session.execute(select(Supplier).where(Supplier.supplier_id == sid)).scalar_one_or_none()
        if exists is not None:
            raise ValidationError("Supplier ID", f"{sid} already exists.")
        sup = Supplier(
            supplier_id=sid,
            mill_name=mill_name.strip(),
            city=city.strip(),
            state=state.strip(),
            pin_code=pin,
            gstin=gst,
            contact_person=contact_person.strip() or "Mill Manager",
            mobile=mob,
            email=eml,
        )
        session.add(sup)
        session.flush()
        session.refresh(sup)
        session.expunge(sup)
        return sup


def update_supplier(
    supplier_id: str,
    *,
    mill_name: str,
    city: str,
    state: str,
    pin_code: str,
    gstin: str,
    contact_person: str,
    mobile: str,
    email: str,
) -> Supplier:
    """Update an existing supplier by supplier_id."""
    sid = validate_supplier_id(supplier_id)
    pin = validate_pin_code(pin_code)
    gst = validate_gstin(gstin)
    mob = validate_indian_mobile(mobile)
    eml = validate_email(email)
    if not mill_name.strip() or not city.strip() or not state.strip():
        raise ValidationError("Mill / Location", "Mill name, city, and state are required.")

    with get_session() as session:
        sup = session.execute(select(Supplier).where(Supplier.supplier_id == sid)).scalar_one_or_none()
        if sup is None:
            raise ValidationError("Supplier ID", f"{sid} not found.")
        sup.mill_name = mill_name.strip()
        sup.city = city.strip()
        sup.state = state.strip()
        sup.pin_code = pin
        sup.gstin = gst
        sup.contact_person = contact_person.strip() or sup.contact_person
        sup.mobile = mob
        sup.email = eml
        session.flush()
        session.refresh(sup)
        session.expunge(sup)
        return sup


def delete_supplier(supplier_id: str) -> None:
    """Delete a supplier if it has no linked stock movements."""
    sid = validate_supplier_id(supplier_id)
    with get_session() as session:
        sup = session.execute(select(Supplier).where(Supplier.supplier_id == sid)).scalar_one_or_none()
        if sup is None:
            raise ValidationError("Supplier ID", f"{sid} not found.")
        linked = session.execute(
            select(StockMovement).where(StockMovement.supplier_id == sup.id).limit(1)
        ).scalar_one_or_none()
        if linked is not None:
            raise ValidationError("Supplier", f"Cannot delete {sid} because it has stock ledger history.")
        session.delete(sup)


# ---------------------------------------------------------------------------
# Rice Warehouses
# ---------------------------------------------------------------------------
def list_warehouses(search: str = "") -> List[Warehouse]:
    """Return all rice warehouses optionally filtered by search text."""
    with get_session() as session:
        stmt = select(Warehouse).order_by(Warehouse.warehouse_code.asc())
        q = search.strip()
        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    Warehouse.warehouse_code.ilike(like),
                    Warehouse.name.ilike(like),
                    Warehouse.city.ilike(like),
                    Warehouse.state.ilike(like),
                )
            )
        rows = session.execute(stmt).scalars().all()
        for r in rows:
            session.expunge(r)
        return list(rows)


def create_warehouse(
    *,
    warehouse_code: str,
    name: str,
    city: str,
    state: str,
    pin_code: str,
    capacity_kg: float,
    reorder_level_kg: float,
    temperature_c: float,
    humidity_pct: float,
    svg_x: float = 360.0,
    svg_y: float = 420.0,
) -> Warehouse:
    """Create a new Indian rice warehouse."""
    code = warehouse_code.strip().upper()
    if not code or len(code) < 3:
        raise ValidationError("Warehouse Code", "must be at least 3 characters (e.g. WH-BLR).")
    pin = validate_pin_code(pin_code)
    cap = validate_positive_float("Capacity (kg)", capacity_kg)
    reorder = validate_positive_float("Reorder Level (kg)", reorder_level_kg, allow_zero=True)
    if reorder > cap:
        raise ValidationError("Reorder Level", "cannot exceed warehouse capacity.")
    if not (0.0 <= float(humidity_pct) <= 100.0):
        raise ValidationError("Humidity (%)", "must be between 0 and 100.")
    if not (-5.0 <= float(temperature_c) <= 60.0):
        raise ValidationError("Temperature (°C)", "must be between -5 and 60.")

    with get_session() as session:
        exists = session.execute(select(Warehouse).where(Warehouse.warehouse_code == code)).scalar_one_or_none()
        if exists is not None:
            raise ValidationError("Warehouse Code", f"{code} already exists.")
        wh = Warehouse(
            warehouse_code=code,
            name=name.strip(),
            city=city.strip(),
            state=state.strip(),
            pin_code=pin,
            capacity_kg=cap,
            current_stock_kg=0.0,
            reorder_level_kg=reorder,
            temperature_c=round(float(temperature_c), 1),
            humidity_pct=round(float(humidity_pct), 1),
            svg_x=float(svg_x),
            svg_y=float(svg_y),
        )
        session.add(wh)
        session.flush()
        session.refresh(wh)
        session.expunge(wh)

    if code not in core_registry.network_graph.nodes:
        core_registry.network_graph.add_node(
            LogisticsNode(code, name.strip(), city.strip(), state.strip(), "warehouse", float(svg_x), float(svg_y))
        )
        if "HUB-DEL" in core_registry.network_graph.nodes:
            core_registry.network_graph.add_edge(code, "HUB-DEL", 520.0, 9.8, 1850.0, highway="NH-Link")
    return wh


def update_warehouse(
    warehouse_code: str,
    *,
    name: str,
    city: str,
    state: str,
    pin_code: str,
    capacity_kg: float,
    reorder_level_kg: float,
    temperature_c: float,
    humidity_pct: float,
) -> Warehouse:
    """Update warehouse details and manual storage conditions."""
    code = warehouse_code.strip().upper()
    pin = validate_pin_code(pin_code)
    cap = validate_positive_float("Capacity (kg)", capacity_kg)
    reorder = validate_positive_float("Reorder Level (kg)", reorder_level_kg, allow_zero=True)
    if reorder > cap:
        raise ValidationError("Reorder Level", "cannot exceed warehouse capacity.")
    if not (0.0 <= float(humidity_pct) <= 100.0):
        raise ValidationError("Humidity (%)", "must be between 0 and 100.")
    if not (-5.0 <= float(temperature_c) <= 60.0):
        raise ValidationError("Temperature (°C)", "must be between -5 and 60.")

    with get_session() as session:
        wh = session.execute(select(Warehouse).where(Warehouse.warehouse_code == code)).scalar_one_or_none()
        if wh is None:
            raise ValidationError("Warehouse Code", f"{code} not found.")
        if cap < wh.current_stock_kg:
            raise ValidationError(
                "Capacity (kg)",
                f"Cannot reduce capacity below current stock ({wh.current_stock_kg:,.1f} kg).",
            )
        wh.name = name.strip()
        wh.city = city.strip()
        wh.state = state.strip()
        wh.pin_code = pin
        wh.capacity_kg = cap
        wh.reorder_level_kg = reorder
        wh.temperature_c = round(float(temperature_c), 1)
        wh.humidity_pct = round(float(humidity_pct), 1)
        wh.updated_at = datetime.now()
        session.flush()
        session.refresh(wh)
        session.expunge(wh)
        return wh


def delete_warehouse(warehouse_code: str) -> None:
    """Delete a warehouse if it holds zero stock and has no shipments/movements."""
    code = warehouse_code.strip().upper()
    with get_session() as session:
        wh = session.execute(select(Warehouse).where(Warehouse.warehouse_code == code)).scalar_one_or_none()
        if wh is None:
            raise ValidationError("Warehouse Code", f"{code} not found.")
        if wh.current_stock_kg > 0:
            raise ValidationError("Warehouse", f"Cannot delete {code} while it still holds {wh.current_stock_kg:.1f} kg rice.")
        has_shipments = session.execute(select(Shipment).where(Shipment.warehouse_id == wh.id).limit(1)).scalar_one_or_none()
        has_movements = session.execute(
            select(StockMovement).where(StockMovement.warehouse_id == wh.id).limit(1)
        ).scalar_one_or_none()
        if has_shipments or has_movements:
            raise ValidationError("Warehouse", f"Cannot delete {code} because shipments or stock movements reference it.")
        session.delete(wh)


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------
def list_customers(search: str = "") -> List[Customer]:
    """Return all customers optionally filtered by search text."""
    with get_session() as session:
        stmt = select(Customer).order_by(Customer.customer_id.asc())
        q = search.strip()
        if q:
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    Customer.customer_id.ilike(like),
                    Customer.name.ilike(like),
                    Customer.city.ilike(like),
                    Customer.state.ilike(like),
                    Customer.gstin.ilike(like),
                )
            )
        rows = session.execute(stmt).scalars().all()
        for r in rows:
            session.expunge(r)
        return list(rows)


def create_customer(
    *,
    customer_id: str,
    name: str,
    business_type: str,
    city: str,
    state: str,
    hub_node_id: str,
    pin_code: str,
    gstin: str,
    mobile: str,
    email: str,
) -> Customer:
    """Create a validated Indian customer."""
    cid = validate_customer_id(customer_id)
    pin = validate_pin_code(pin_code)
    gst = validate_gstin(gstin)
    mob = validate_indian_mobile(mobile)
    eml = validate_email(email)
    if not name.strip() or not city.strip() or not state.strip():
        raise ValidationError("Customer", "Name, city, and state are required.")
    if hub_node_id not in core_registry.network_graph.nodes:
        raise ValidationError("Delivery Hub", f"'{hub_node_id}' is not a valid logistics hub.")

    with get_session() as session:
        exists = session.execute(select(Customer).where(Customer.customer_id == cid)).scalar_one_or_none()
        if exists is not None:
            raise ValidationError("Customer ID", f"{cid} already exists.")
        cust = Customer(
            customer_id=cid,
            name=name.strip(),
            business_type=business_type.strip() or "Wholesaler",
            city=city.strip(),
            state=state.strip(),
            hub_node_id=hub_node_id,
            pin_code=pin,
            gstin=gst,
            mobile=mob,
            email=eml,
        )
        session.add(cust)
        session.flush()
        session.refresh(cust)
        session.expunge(cust)
        return cust


def update_customer(
    customer_id: str,
    *,
    name: str,
    business_type: str,
    city: str,
    state: str,
    hub_node_id: str,
    pin_code: str,
    gstin: str,
    mobile: str,
    email: str,
) -> Customer:
    """Update an existing customer."""
    cid = validate_customer_id(customer_id)
    pin = validate_pin_code(pin_code)
    gst = validate_gstin(gstin)
    mob = validate_indian_mobile(mobile)
    eml = validate_email(email)
    if not name.strip() or not city.strip() or not state.strip():
        raise ValidationError("Customer", "Name, city, and state are required.")
    if hub_node_id not in core_registry.network_graph.nodes:
        raise ValidationError("Delivery Hub", f"'{hub_node_id}' is not a valid logistics hub.")

    with get_session() as session:
        cust = session.execute(select(Customer).where(Customer.customer_id == cid)).scalar_one_or_none()
        if cust is None:
            raise ValidationError("Customer ID", f"{cid} not found.")
        cust.name = name.strip()
        cust.business_type = business_type.strip() or cust.business_type
        cust.city = city.strip()
        cust.state = state.strip()
        cust.hub_node_id = hub_node_id
        cust.pin_code = pin
        cust.gstin = gst
        cust.mobile = mob
        cust.email = eml
        session.flush()
        session.refresh(cust)
        session.expunge(cust)
        return cust


def delete_customer(customer_id: str) -> None:
    """Delete a customer if they have no shipments."""
    cid = validate_customer_id(customer_id)
    with get_session() as session:
        cust = session.execute(select(Customer).where(Customer.customer_id == cid)).scalar_one_or_none()
        if cust is None:
            raise ValidationError("Customer ID", f"{cid} not found.")
        has_shipments = session.execute(
            select(Shipment).where(Shipment.customer_id == cust.id).limit(1)
        ).scalar_one_or_none()
        if has_shipments:
            raise ValidationError("Customer", f"Cannot delete {cid} because shipments exist for this customer.")
        session.delete(cust)
