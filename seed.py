"""Seed script for RiceRoute: creates 1 Rice product, 6 warehouses, 10 suppliers, 40 customers, batches, and 300 orders over 6 months."""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from pathlib import Path

from core import ShipmentStatus, core_registry
from models import (
    Base,
    Customer,
    RiceBatch,
    RiceProduct,
    Shipment,
    ShipmentStatusHistory,
    StockMovement,
    Supplier,
    SupplierDeliveryLog,
    Warehouse,
    get_engine,
    get_session,
    init_db,
)
from models.database import DEFAULT_DB_PATH
from services import rebuild_core_registry


SUPPLIERS_DATA = [
    ("SUP-1001", "Satluj Agro Rice Mills", "Ludhiana", "Punjab", "141001", "03AABCS1429B1Z5", "Harpreet Singh", "+91-9814011223", "dispatch@satlujmills.in"),
    ("SUP-1002", "Karnal Golden Paddy Millers", "Karnal", "Haryana", "132001", "06AABCK2814C1Z2", "Rajesh Sharma", "+91-9812022334", "supply@karnalgolden.in"),
    ("SUP-1003", "Mahanadi Grain Processors", "Raipur", "Chhattisgarh", "492001", "22AABCM4412D1Z8", "Devendra Verma", "+91-9425233445", "orders@mahanadigrain.in"),
    ("SUP-1004", "Krishna Delta Rice Co.", "Vijayawada", "Andhra Pradesh", "520001", "37AABCK7721E1Z4", "Srinivas Rao", "+91-9848044556", "mills@krishnadelta.in"),
    ("SUP-1005", "Cauvery Harvest Rice Mill", "Thanjavur", "Tamil Nadu", "613001", "33AABCC5531F1Z1", "Karthik Sundaram", "+91-9443155667", "ops@cauveryharvest.in"),
    ("SUP-1006", "Damodar Valley Agro Mill", "Bardhaman", "West Bengal", "713101", "19AABCD6642G1Z9", "Anirban Chatterjee", "+91-9830066778", "mill@damodaragro.in"),
    ("SUP-1007", "Narmada Paddy & Hullers", "Jabalpur", "Madhya Pradesh", "482001", "23AABCN8853H1Z6", "Pradeep Tiwari", "+91-9425177889", "sales@narmadapaddy.in"),
    ("SUP-1008", "Ganga Plains Rice Millers", "Varanasi", "Uttar Pradesh", "221001", "09AABCG9964J1Z3", "Alok Mishra", "+91-9415288990", "info@gangaplains.in"),
    ("SUP-1009", "Godavari Rice Enterprise", "Nizamabad", "Telangana", "503001", "36AABCG3175K1Z7", "Venkatesh Reddy", "+91-9849099001", "supply@godavaririce.in"),
    ("SUP-1010", "Kaveri Basin Milling Works", "Mandya", "Karnataka", "571401", "29AABCK1286L1Z0", "Mahesh Gowda", "+91-9845100112", "dispatch@kaveribasin.in"),
]

WAREHOUSES_DATA = [
    ("WH-LDH", "Ludhiana Grain Silo", "Ludhiana", "Punjab", "141003", 180000.0, 30000.0, 17.5, 52.0, 255.0, 195.0),
    ("WH-KRN", "Karnal Paddy Depot", "Karnal", "Haryana", "132001", 160000.0, 25000.0, 18.0, 54.0, 280.0, 232.0),
    ("WH-RPR", "Raipur Rice Vault", "Raipur", "Chhattisgarh", "492004", 200000.0, 35000.0, 19.2, 57.0, 425.0, 455.0),
    ("WH-BZA", "Vijayawada Delta Silo", "Vijayawada", "Andhra Pradesh", "520007", 175000.0, 28000.0, 20.5, 60.0, 390.0, 625.0),
    ("WH-TNJ", "Thanjavur Cauvery Depot", "Thanjavur", "Tamil Nadu", "613005", 150000.0, 25000.0, 21.0, 61.0, 345.0, 775.0),
    ("WH-BWN", "Bardhaman Bengal Silo", "Bardhaman", "West Bengal", "713104", 140000.0, 32000.0, 26.5, 71.0, 565.0, 415.0),  # Low stock & warm/humid alert demo
]

HUB_LOCATIONS = [
    ("HUB-DEL", "New Delhi", "Delhi", "110001", "07"),
    ("HUB-JAI", "Jaipur", "Rajasthan", "302001", "08"),
    ("HUB-LKO", "Lucknow", "Uttar Pradesh", "226001", "09"),
    ("HUB-PAT", "Patna", "Bihar", "800001", "10"),
    ("HUB-CCU", "Kolkata", "West Bengal", "700001", "19"),
    ("HUB-BOM", "Mumbai", "Maharashtra", "400001", "27"),
    ("HUB-HYD", "Hyderabad", "Telangana", "500001", "36"),
    ("HUB-BLR", "Bengaluru", "Karnataka", "560001", "29"),
]

CUSTOMER_PREFIXES = [
    "Bharat", "Annapurna", "Swastik", "Deccan", "Indus", "Kisan", "Mahalaxmi", "Nava",
    "Surya", "Tirupati", "Shakti", "Pragati", "Vindhya", "Gomti", "Konkan", "Coromandel",
    "Malabar", "Marwar", "Magadh", "Bhojpur",
]
CUSTOMER_SUFFIXES = [
    "Grain Traders", "Food Mart", "Wholesale Depot", "Provisions Ltd",
    "Supermarket Chain", "Agri Distributors", "Catering Supply", "Retail Stores",
]
BUSINESS_TYPES = ["Wholesaler", "Retail Chain", "Institutional Kitchen", "Distributor"]


def seed_database(reset: bool = True, db_path: Path | None = None) -> dict[str, int]:
    """Populate SQLite with fictional Indian rice supply chain data."""
    target_db = db_path or DEFAULT_DB_PATH
    if reset and target_db.exists():
        get_engine().dispose()
        target_db.unlink()

    init_db()
    rng = random.Random(42)
    today = date.today()
    now = datetime.now()

    with get_session() as session:
        # Clear any existing data if reset=False on clean DB
        if not reset:
            Base.metadata.drop_all(bind=get_engine())
            Base.metadata.create_all(bind=get_engine())

        # 1. Single Rice Product
        session.add(
            RiceProduct(
                id=1,
                product_code="RICE-IND-001",
                name="Rice",
                unit="kg",
                hsn_code="1006",
                standard_price_per_kg_inr=44.50,
                shelf_life_days=365,
                ideal_temp_c=18.5,
                ideal_humidity_pct=55.0,
                description="Standard food-grade Indian Rice stored, tracked, and dispatched solely in kilograms (kg).",
                updated_at=now,
            )
        )

        # 2. 10 Suppliers
        suppliers: list[Supplier] = []
        for sid, mill, city, state, pin, gst, contact, mobile, email in SUPPLIERS_DATA:
            sup = Supplier(
                supplier_id=sid,
                mill_name=mill,
                city=city,
                state=state,
                pin_code=pin,
                gstin=gst,
                contact_person=contact,
                mobile=mobile,
                email=email,
                created_at=now - timedelta(days=200),
            )
            session.add(sup)
            suppliers.append(sup)

        # 3. 6 Warehouses
        warehouses: list[Warehouse] = []
        for code, name, city, state, pin, cap, reorder, temp, hum, sx, sy in WAREHOUSES_DATA:
            wh = Warehouse(
                warehouse_code=code,
                name=name,
                city=city,
                state=state,
                pin_code=pin,
                capacity_kg=cap,
                current_stock_kg=0.0,
                reorder_level_kg=reorder,
                temperature_c=temp,
                humidity_pct=hum,
                svg_x=sx,
                svg_y=sy,
                updated_at=now,
            )
            session.add(wh)
            warehouses.append(wh)

        # 4. 40 Customers across India
        customers: list[Customer] = []
        for idx in range(40):
            cid = f"CUS-{2001 + idx:04d}"
            hub_id, city, state, base_pin, state_code = HUB_LOCATIONS[idx % len(HUB_LOCATIONS)]
            pin_num = int(base_pin) + (idx // len(HUB_LOCATIONS))
            name = f"{CUSTOMER_PREFIXES[idx % len(CUSTOMER_PREFIXES)]} {CUSTOMER_SUFFIXES[idx % len(CUSTOMER_SUFFIXES)]}"
            if idx >= 20:
                name = f"{city} {name}"
            gstin = f"{state_code}AABC{chr(65 + (idx % 26))}{1000 + idx:04d}R1Z{idx % 10}"
            mobile = f"+91-{9000000000 + idx * 135791 % 999999999:09d}"
            # Ensure mobile starts with 6-9
            mobile = f"+91-9{100000000 + idx * 1234567 % 899999999:09d}"
            email = f"orders.{cid.lower()}@riceroute-buyers.in"
            cust = Customer(
                customer_id=cid,
                name=name,
                business_type=BUSINESS_TYPES[idx % len(BUSINESS_TYPES)],
                city=city,
                state=state,
                hub_node_id=hub_id,
                pin_code=str(pin_num),
                gstin=gstin,
                mobile=mobile,
                email=email,
                created_at=now - timedelta(days=190),
            )
            session.add(cust)
            customers.append(cust)

        session.flush()

        # 5. Seed inbound batches & supplier delivery logs over last 6 months
        batch_seq = 1
        # Target initial available stock per warehouse (WH-BWN intentionally low below 32,000 reorder)
        target_batches = {
            "WH-LDH": [(110, 22000.0, 20), (45, 38000.0, 180), (15, 42000.0, 260)],
            "WH-KRN": [(95, 18000.0, 24), (40, 34000.0, 195), (12, 36000.0, 280)],
            "WH-RPR": [(85, 25000.0, 45), (35, 48000.0, 210), (10, 52000.0, 300)],
            "WH-BZA": [(90, 20000.0, 38), (38, 41000.0, 205), (14, 39000.0, 275)],
            "WH-TNJ": [(80, 19000.0, 28), (32, 32000.0, 190), (8, 35000.0, 290)],
            "WH-BWN": [(100, 11000.0, 16), (25, 14000.0, 175)],  # Total 25,000 kg < 32,000 reorder!
        }

        wh_batches_map: dict[str, list[RiceBatch]] = {w.warehouse_code: [] for w in warehouses}
        for wh in warehouses:
            for idx_b, (milled_ago, qty_kg, exp_in_days) in enumerate(target_batches[wh.warehouse_code]):
                sup = suppliers[(warehouses.index(wh) + idx_b * 2) % len(suppliers)]
                mill_date = today - timedelta(days=milled_ago)
                exp_date = today + timedelta(days=exp_in_days)
                bnum = f"BCH-{today.year}-{batch_seq:04d}"
                batch_seq += 1
                batch = RiceBatch(
                    batch_number=bnum,
                    warehouse_id=wh.id,
                    supplier_id=sup.id,
                    milling_date=mill_date,
                    expiry_date=exp_date,
                    initial_kg=qty_kg + 18000.0,  # Part of it already consumed in historical outbound orders
                    remaining_kg=qty_kg,
                    created_at=datetime.combine(mill_date + timedelta(days=3), datetime.min.time()),
                )
                session.add(batch)
                wh.current_stock_kg = round(wh.current_stock_kg + qty_kg, 2)
                wh_batches_map[wh.warehouse_code].append(batch)

                # Historical inbound movement for the initial lot
                session.add(
                    StockMovement(
                        movement_type="INBOUND",
                        warehouse_id=wh.id,
                        supplier_id=sup.id,
                        batch_number=bnum,
                        milling_date=mill_date,
                        expiry_date=exp_date,
                        quantity_kg=batch.initial_kg,
                        note=f"Mill receipt from {sup.mill_name}",
                        created_at=datetime.combine(mill_date + timedelta(days=3), datetime.min.time()),
                    )
                )

        # Extra supplier delivery logs over 6 months (50 logs across 10 suppliers for rich scorecard differentiation)
        for sup_idx, sup in enumerate(suppliers):
            for log_i in range(5):
                wh = warehouses[(sup_idx + log_i) % len(warehouses)]
                days_ago = 170 - log_i * 32 - sup_idx
                exp_d = today - timedelta(days=max(5, days_ago))
                # Vary supplier reliability deterministically
                delay_days = 0 if (sup_idx + log_i) % 4 != 0 else rng.choice([1, 2, 3])
                if sup_idx in (0, 1, 3, 4):
                    delay_days = 0 if log_i != 4 else 1
                act_d = exp_d + timedelta(days=delay_days)
                ordered = float(rng.choice([12000, 15000, 18000, 20000]))
                rej_pct = (sup_idx % 5) * 0.008 + (0.015 if delay_days > 1 else 0.002)
                rejected = round(ordered * rej_pct, 1)
                accepted = round(ordered - rejected, 1)
                lead = round(3.0 + (sup_idx % 4) * 1.1 + delay_days * 0.8, 1)
                session.add(
                    SupplierDeliveryLog(
                        supplier_id=sup.id,
                        warehouse_id=wh.id,
                        expected_date=exp_d,
                        actual_date=act_d,
                        lead_time_days=lead,
                        ordered_kg=ordered,
                        accepted_kg=accepted,
                        rejected_kg=rejected,
                        created_at=datetime.combine(act_d, datetime.min.time()),
                    )
                )

        # 6. 300 Orders / Shipments over 6 months (180 days)
        metrics = ("distance", "time", "cost")
        active_statuses = [
            ShipmentStatus.PLACED,
            ShipmentStatus.QUEUED,
            ShipmentStatus.PICKED,
            ShipmentStatus.PACKED,
            ShipmentStatus.SHIPPED,
            ShipmentStatus.IN_TRANSIT,
            ShipmentStatus.DELAYED,
        ]

        for i in range(1, 301):
            shp_id = f"SHP-{today.year}-{i:06d}"
            trk_num = f"TRK{today.year % 100:02d}IND{i:05d}"
            cust = customers[rng.randrange(len(customers))]
            wh = warehouses[rng.randrange(len(warehouses))]
            metric = metrics[i % 3]
            route = core_registry.network_graph.dijkstra(wh.warehouse_code, cust.hub_node_id, metric=metric)
            qty = float(rng.choice([250, 400, 500, 750, 1000, 1250, 1500, 2000, 2500]))
            is_express = (i % 4 == 0)

            # Distribute 260 historical orders across past 180..7 days, and 40 recent orders in last 6 days
            if i <= 255:
                days_ago = rng.randint(7, 179)
                order_dt = datetime.combine(today - timedelta(days=days_ago), datetime.min.time()) + timedelta(
                    hours=rng.randint(7, 19), minutes=rng.randint(0, 59)
                )
                status = ShipmentStatus.CANCELLED if i % 25 == 0 else ShipmentStatus.DELIVERED
            else:
                days_ago = rng.randint(0, 6)
                order_dt = datetime.combine(today - timedelta(days=days_ago), datetime.min.time()) + timedelta(
                    hours=rng.randint(8, 17), minutes=rng.randint(0, 59)
                )
                # Ensure plenty of Queued orders for conveyor belt (both express and normal)
                if i >= 285:
                    status = ShipmentStatus.QUEUED
                else:
                    status = active_statuses[(i - 256) % len(active_statuses)]

            est_transit_days = max(1, int(round(route.total_hours / 8.0)) + (0 if is_express else 1))
            expected_d = order_dt.date() + timedelta(days=est_transit_days)

            actual_d = None
            if status == ShipmentStatus.DELIVERED:
                # ~84% on time, ~16% 1-3 days late
                lateness = 0 if rng.random() < 0.84 else rng.choice([1, 2, 3])
                early = -1 if (lateness == 0 and rng.random() < 0.25) else 0
                actual_d = expected_d + timedelta(days=lateness + early)
                if actual_d > today:
                    actual_d = today

            batch_summary = ""
            if status in (
                ShipmentStatus.PICKED,
                ShipmentStatus.PACKED,
                ShipmentStatus.SHIPPED,
                ShipmentStatus.IN_TRANSIT,
                ShipmentStatus.DELIVERED,
            ):
                b = wh_batches_map[wh.warehouse_code][0]
                batch_summary = f"{b.batch_number} ({qty:.0f} kg, exp {b.expiry_date.isoformat()})"

            shp = Shipment(
                shipment_id=shp_id,
                tracking_number=trk_num,
                customer_id=cust.id,
                warehouse_id=wh.id,
                destination_hub=cust.hub_node_id,
                quantity_kg=qty,
                is_express=is_express,
                priority_rank=1 if is_express else 5,
                route_metric=metric,
                route_path=" -> ".join(route.path),
                route_distance_km=route.total_distance_km,
                route_hours=route.total_hours,
                route_cost_inr=round((qty / 1000.0) * route.total_cost_per_ton_inr, 2),
                status=status,
                order_date=order_dt,
                expected_date=expected_d,
                actual_date=actual_d,
                batch_allocations_summary=batch_summary,
                notes="Express priority rice dispatch" if is_express else "Standard rice dispatch",
            )
            session.add(shp)
            session.flush()

            # Record historical outbound ledger entry for dispatched orders
            if batch_summary:
                b = wh_batches_map[wh.warehouse_code][0]
                session.add(
                    StockMovement(
                        movement_type="OUTBOUND",
                        warehouse_id=wh.id,
                        shipment_id=shp_id,
                        batch_number=b.batch_number,
                        milling_date=b.milling_date,
                        expiry_date=b.expiry_date,
                        quantity_kg=qty,
                        note=f"FEFO dispatch to {cust.name}",
                        created_at=order_dt + timedelta(hours=3),
                    )
                )

            # Build full status history stack entries
            lifecycle_map = {
                ShipmentStatus.PLACED: [ShipmentStatus.PLACED],
                ShipmentStatus.QUEUED: [ShipmentStatus.PLACED, ShipmentStatus.QUEUED],
                ShipmentStatus.PICKED: [ShipmentStatus.PLACED, ShipmentStatus.QUEUED, ShipmentStatus.PICKED],
                ShipmentStatus.PACKED: [
                    ShipmentStatus.PLACED,
                    ShipmentStatus.QUEUED,
                    ShipmentStatus.PICKED,
                    ShipmentStatus.PACKED,
                ],
                ShipmentStatus.SHIPPED: [
                    ShipmentStatus.PLACED,
                    ShipmentStatus.QUEUED,
                    ShipmentStatus.PICKED,
                    ShipmentStatus.PACKED,
                    ShipmentStatus.SHIPPED,
                ],
                ShipmentStatus.IN_TRANSIT: [
                    ShipmentStatus.PLACED,
                    ShipmentStatus.QUEUED,
                    ShipmentStatus.PICKED,
                    ShipmentStatus.PACKED,
                    ShipmentStatus.SHIPPED,
                    ShipmentStatus.IN_TRANSIT,
                ],
                ShipmentStatus.DELIVERED: [
                    ShipmentStatus.PLACED,
                    ShipmentStatus.QUEUED,
                    ShipmentStatus.PICKED,
                    ShipmentStatus.PACKED,
                    ShipmentStatus.SHIPPED,
                    ShipmentStatus.IN_TRANSIT,
                    ShipmentStatus.DELIVERED,
                ],
                ShipmentStatus.DELAYED: [
                    ShipmentStatus.PLACED,
                    ShipmentStatus.QUEUED,
                    ShipmentStatus.PICKED,
                    ShipmentStatus.PACKED,
                    ShipmentStatus.SHIPPED,
                    ShipmentStatus.DELAYED,
                ],
                ShipmentStatus.CANCELLED: [ShipmentStatus.PLACED, ShipmentStatus.QUEUED, ShipmentStatus.CANCELLED],
            }
            steps = lifecycle_map[status]
            for step_idx, st in enumerate(steps):
                step_dt = order_dt + timedelta(hours=step_idx * 4)
                if st == ShipmentStatus.DELIVERED and actual_d is not None:
                    step_dt = datetime.combine(actual_d, datetime.min.time()) + timedelta(hours=14)
                loc = f"{cust.city}, {cust.state}" if st == ShipmentStatus.DELIVERED else f"{wh.city}, {wh.state}"
                session.add(
                    ShipmentStatusHistory(
                        shipment_pk=shp.id,
                        shipment_id=shp_id,
                        status=st,
                        location=loc,
                        note=f"Order {st.lower()} at {loc}",
                        changed_at=step_dt,
                    )
                )

        # Add 2 warehouse-to-warehouse transfer records to demonstrate transfers in ledger
        wh_src, wh_dst = warehouses[2], warehouses[5]
        b_src = wh_batches_map[wh_src.warehouse_code][1]
        t_dt = now - timedelta(days=9)
        session.add(
            StockMovement(
                movement_type="TRANSFER_OUT",
                warehouse_id=wh_src.id,
                counterpart_warehouse_id=wh_dst.id,
                batch_number=b_src.batch_number,
                milling_date=b_src.milling_date,
                expiry_date=b_src.expiry_date,
                quantity_kg=4000.0,
                note=f"Rebalance transfer to {wh_dst.warehouse_code}",
                created_at=t_dt,
            )
        )
        session.add(
            StockMovement(
                movement_type="TRANSFER_IN",
                warehouse_id=wh_dst.id,
                counterpart_warehouse_id=wh_src.id,
                batch_number=f"{b_src.batch_number}-TRN01",
                milling_date=b_src.milling_date,
                expiry_date=b_src.expiry_date,
                quantity_kg=4000.0,
                note=f"Rebalance receipt from {wh_src.warehouse_code}",
                created_at=t_dt + timedelta(hours=10),
            )
        )

    summary = rebuild_core_registry()
    return {
        "warehouses": len(WAREHOUSES_DATA),
        "suppliers": len(SUPPLIERS_DATA),
        "customers": 40,
        "orders": 300,
        **summary,
    }


if __name__ == "__main__":
    result = seed_database(reset=True)
    print("RiceRoute database seeded successfully:", result)
