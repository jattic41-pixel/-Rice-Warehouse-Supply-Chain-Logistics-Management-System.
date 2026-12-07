"""Pandas and NumPy analytics for RiceRoute delivery, inventory turnover, order frequency, and supplier scoring."""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sqlalchemy import select

from models import Customer, Shipment, StockMovement, Supplier, SupplierDeliveryLog, Warehouse, get_session


def _in_date_range(dt_series: pd.Series, start_date: Optional[date], end_date: Optional[date]) -> pd.Series:
    mask = pd.Series(True, index=dt_series.index)
    if start_date is not None:
        mask &= dt_series >= pd.Timestamp(datetime.combine(start_date, time.min))
    if end_date is not None:
        mask &= dt_series <= pd.Timestamp(datetime.combine(end_date, time.max))
    return mask


def compute_delivery_analytics(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Compute delivery time statistics and on-time delivery percentage using Pandas & NumPy."""
    with get_session() as session:
        shipments = session.execute(select(Shipment)).scalars().all()
        warehouses = {w.id: w for w in session.execute(select(Warehouse)).scalars().all()}

    if not shipments:
        return {
            "total_orders": 0,
            "delivered_orders": 0,
            "delayed_orders": 0,
            "cancelled_orders": 0,
            "on_time_pct": 0.0,
            "avg_delivery_days": 0.0,
            "median_delivery_days": 0.0,
            "p95_delivery_days": 0.0,
            "avg_delay_days": 0.0,
            "by_warehouse": pd.DataFrame(),
            "delivery_df": pd.DataFrame(),
        }

    records = []
    for s in shipments:
        wh = warehouses.get(s.warehouse_id)
        records.append(
            {
                "shipment_id": s.shipment_id,
                "warehouse_code": wh.warehouse_code if wh else "",
                "warehouse_name": wh.name if wh else "",
                "destination_hub": s.destination_hub,
                "quantity_kg": float(s.quantity_kg),
                "is_express": bool(s.is_express),
                "status": s.status,
                "order_date": pd.Timestamp(s.order_date),
                "expected_date": pd.Timestamp(s.expected_date),
                "actual_date": pd.Timestamp(s.actual_date) if s.actual_date else pd.NaT,
                "route_distance_km": float(s.route_distance_km),
                "route_cost_inr": float(s.route_cost_inr),
            }
        )
    df = pd.DataFrame(records)
    df = df[_in_date_range(df["order_date"], start_date, end_date)].copy()

    if df.empty:
        return {
            "total_orders": 0,
            "delivered_orders": 0,
            "delayed_orders": 0,
            "cancelled_orders": 0,
            "on_time_pct": 0.0,
            "avg_delivery_days": 0.0,
            "median_delivery_days": 0.0,
            "p95_delivery_days": 0.0,
            "avg_delay_days": 0.0,
            "by_warehouse": pd.DataFrame(),
            "delivery_df": df,
        }

    delivered = df[(df["status"] == "Delivered") & df["actual_date"].notna()].copy()
    if not delivered.empty:
        order_day = delivered["order_date"].dt.normalize()
        delivered["delivery_days"] = (delivered["actual_date"] - order_day).dt.days.clip(lower=0).astype(float)
        delivered["delay_days"] = (delivered["actual_date"] - delivered["expected_date"]).dt.days.astype(float)
        delivered["on_time"] = delivered["actual_date"] <= delivered["expected_date"]

        days_arr = delivered["delivery_days"].to_numpy(dtype=float)
        late_arr = np.maximum(0.0, delivered["delay_days"].to_numpy(dtype=float))
        on_time_pct = float(np.mean(delivered["on_time"].to_numpy(dtype=float)) * 100.0)
        avg_days = float(np.mean(days_arr))
        median_days = float(np.median(days_arr))
        p95_days = float(np.percentile(days_arr, 95))
        late_only = late_arr[late_arr > 0]
        avg_delay = float(np.mean(late_only)) if late_only.size > 0 else 0.0

        by_wh = (
            delivered.groupby(["warehouse_code", "warehouse_name"], as_index=False)
            .agg(
                delivered_orders=("shipment_id", "count"),
                total_kg=("quantity_kg", "sum"),
                avg_delivery_days=("delivery_days", "mean"),
                on_time_pct=("on_time", lambda x: float(np.mean(x) * 100.0)),
            )
            .sort_values("delivered_orders", ascending=False)
        )
        by_wh["avg_delivery_days"] = by_wh["avg_delivery_days"].round(2)
        by_wh["on_time_pct"] = by_wh["on_time_pct"].round(1)
    else:
        on_time_pct = avg_days = median_days = p95_days = avg_delay = 0.0
        by_wh = pd.DataFrame()

    return {
        "total_orders": int(len(df)),
        "delivered_orders": int(len(delivered)),
        "delayed_orders": int((df["status"] == "Delayed").sum()),
        "cancelled_orders": int((df["status"] == "Cancelled").sum()),
        "on_time_pct": round(on_time_pct, 1),
        "avg_delivery_days": round(avg_days, 2),
        "median_delivery_days": round(median_days, 2),
        "p95_delivery_days": round(p95_days, 2),
        "avg_delay_days": round(avg_delay, 2),
        "by_warehouse": by_wh,
        "delivery_df": delivered,
    }


def compute_inventory_turnover(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Compute rice inflow, outflow, transfers, and stock turnover ratio using Pandas & NumPy."""
    with get_session() as session:
        movements = session.execute(select(StockMovement)).scalars().all()
        warehouses = session.execute(select(Warehouse).order_by(Warehouse.warehouse_code)).scalars().all()

    wh_df = pd.DataFrame(
        [
            {
                "warehouse_id": w.id,
                "warehouse_code": w.warehouse_code,
                "warehouse_name": w.name,
                "city": w.city,
                "capacity_kg": float(w.capacity_kg),
                "current_stock_kg": float(w.current_stock_kg),
                "reorder_level_kg": float(w.reorder_level_kg),
            }
            for w in warehouses
        ]
    )

    if not movements:
        wh_df["inflow_kg"] = 0.0
        wh_df["outflow_kg"] = 0.0
        wh_df["turnover_ratio"] = 0.0
        return {
            "total_inflow_kg": 0.0,
            "total_outflow_kg": 0.0,
            "total_transfer_kg": 0.0,
            "total_current_stock_kg": float(wh_df["current_stock_kg"].sum()) if not wh_df.empty else 0.0,
            "overall_turnover_ratio": 0.0,
            "warehouse_summary": wh_df,
            "monthly_flow": pd.DataFrame(),
        }

    mov_df = pd.DataFrame(
        [
            {
                "warehouse_id": m.warehouse_id,
                "movement_type": m.movement_type,
                "quantity_kg": float(m.quantity_kg),
                "created_at": pd.Timestamp(m.created_at),
            }
            for m in movements
        ]
    )
    mov_df = mov_df[_in_date_range(mov_df["created_at"], start_date, end_date)].copy()

    inflow_mask = mov_df["movement_type"].isin(["INBOUND", "TRANSFER_IN"])
    outflow_mask = mov_df["movement_type"].isin(["OUTBOUND", "TRANSFER_OUT"])
    transfer_mask = mov_df["movement_type"].isin(["TRANSFER_OUT"])

    total_inflow = float(mov_df.loc[inflow_mask, "quantity_kg"].sum())
    total_outflow = float(mov_df.loc[outflow_mask, "quantity_kg"].sum())
    total_transfer = float(mov_df.loc[transfer_mask, "quantity_kg"].sum())
    total_stock = float(wh_df["current_stock_kg"].sum()) if not wh_df.empty else 0.0

    # Per-warehouse inflow, outflow, turnover
    if not wh_df.empty:
        in_by_wh = mov_df[inflow_mask].groupby("warehouse_id")["quantity_kg"].sum()
        out_by_wh = mov_df[outflow_mask].groupby("warehouse_id")["quantity_kg"].sum()
        wh_df["inflow_kg"] = wh_df["warehouse_id"].map(in_by_wh).fillna(0.0).round(1)
        wh_df["outflow_kg"] = wh_df["warehouse_id"].map(out_by_wh).fillna(0.0).round(1)
        denom = np.maximum(wh_df["current_stock_kg"].to_numpy(dtype=float), 1.0)
        wh_df["turnover_ratio"] = np.round(wh_df["outflow_kg"].to_numpy(dtype=float) / denom, 2)
        wh_df["utilization_pct"] = np.round(
            (wh_df["current_stock_kg"].to_numpy(dtype=float) / np.maximum(wh_df["capacity_kg"].to_numpy(dtype=float), 1.0)) * 100.0,
            1,
        )

    mov_df["month"] = mov_df["created_at"].dt.to_period("M").astype(str)
    mov_df["flow_bucket"] = np.where(mov_df["movement_type"].isin(["INBOUND", "TRANSFER_IN"]), "Inflow", "Outflow")
    monthly_flow = (
        mov_df.groupby(["month", "flow_bucket"], as_index=False)["quantity_kg"]
        .sum()
        .pivot(index="month", columns="flow_bucket", values="quantity_kg")
        .fillna(0.0)
        .reset_index()
        .sort_values("month")
    )
    for col in ("Inflow", "Outflow"):
        if col not in monthly_flow.columns:
            monthly_flow[col] = 0.0

    overall_turnover = round(total_outflow / max(total_stock, 1.0), 2)
    return {
        "total_inflow_kg": round(total_inflow, 1),
        "total_outflow_kg": round(total_outflow, 1),
        "total_transfer_kg": round(total_transfer, 1),
        "total_current_stock_kg": round(total_stock, 1),
        "overall_turnover_ratio": overall_turnover,
        "warehouse_summary": wh_df,
        "monthly_flow": monthly_flow,
    }


def compute_order_frequency(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Compute order frequency by day, month, and customer using Pandas & NumPy."""
    with get_session() as session:
        shipments = session.execute(select(Shipment)).scalars().all()
        customers = {c.id: c for c in session.execute(select(Customer)).scalars().all()}

    if not shipments:
        return {
            "mean_order_kg": 0.0,
            "std_order_kg": 0.0,
            "by_day": pd.DataFrame(),
            "by_month": pd.DataFrame(),
            "by_customer": pd.DataFrame(),
        }

    df = pd.DataFrame(
        [
            {
                "shipment_id": s.shipment_id,
                "customer_id": customers[s.customer_id].customer_id if s.customer_id in customers else "",
                "customer_name": customers[s.customer_id].name if s.customer_id in customers else "",
                "customer_city": customers[s.customer_id].city if s.customer_id in customers else "",
                "quantity_kg": float(s.quantity_kg),
                "order_date": pd.Timestamp(s.order_date),
            }
            for s in shipments
        ]
    )
    df = df[_in_date_range(df["order_date"], start_date, end_date)].copy()
    if df.empty:
        return {
            "mean_order_kg": 0.0,
            "std_order_kg": 0.0,
            "by_day": pd.DataFrame(),
            "by_month": pd.DataFrame(),
            "by_customer": pd.DataFrame(),
        }

    qty_arr = df["quantity_kg"].to_numpy(dtype=float)
    df["day"] = df["order_date"].dt.date.astype(str)
    df["month"] = df["order_date"].dt.to_period("M").astype(str)

    by_day = (
        df.groupby("day", as_index=False)
        .agg(order_count=("shipment_id", "count"), total_kg=("quantity_kg", "sum"))
        .sort_values("day")
    )
    by_month = (
        df.groupby("month", as_index=False)
        .agg(order_count=("shipment_id", "count"), total_kg=("quantity_kg", "sum"))
        .sort_values("month")
    )
    by_customer = (
        df.groupby(["customer_id", "customer_name", "customer_city"], as_index=False)
        .agg(order_count=("shipment_id", "count"), total_kg=("quantity_kg", "sum"))
        .sort_values(["order_count", "total_kg"], ascending=False)
    )

    return {
        "mean_order_kg": round(float(np.mean(qty_arr)), 1),
        "std_order_kg": round(float(np.std(qty_arr)), 1),
        "by_day": by_day,
        "by_month": by_month,
        "by_customer": by_customer,
    }


def compute_supplier_performance(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    """Compute supplier on-time supply %, lead time, rejection rate %, and score out of 100."""
    with get_session() as session:
        suppliers = session.execute(select(Supplier).order_by(Supplier.supplier_id)).scalars().all()
        logs = session.execute(select(SupplierDeliveryLog)).scalars().all()

    if not suppliers:
        return pd.DataFrame()

    sup_base = pd.DataFrame(
        [
            {
                "supplier_pk": s.id,
                "supplier_id": s.supplier_id,
                "mill_name": s.mill_name,
                "city": s.city,
                "state": s.state,
            }
            for s in suppliers
        ]
    )

    if not logs:
        sup_base["deliveries"] = 0
        sup_base["accepted_kg"] = 0.0
        sup_base["rejected_kg"] = 0.0
        sup_base["on_time_supply_pct"] = 100.0
        sup_base["avg_lead_time_days"] = 0.0
        sup_base["rejection_rate_pct"] = 0.0
        sup_base["score"] = 100.0
        sup_base["tier"] = "Gold"
        return sup_base

    log_df = pd.DataFrame(
        [
            {
                "supplier_pk": l.supplier_id,
                "expected_date": pd.Timestamp(l.expected_date),
                "actual_date": pd.Timestamp(l.actual_date),
                "lead_time_days": float(l.lead_time_days),
                "ordered_kg": float(l.ordered_kg),
                "accepted_kg": float(l.accepted_kg),
                "rejected_kg": float(l.rejected_kg),
            }
            for l in logs
        ]
    )
    log_df = log_df[_in_date_range(log_df["actual_date"], start_date, end_date)].copy()

    if log_df.empty:
        sup_base["deliveries"] = 0
        sup_base["accepted_kg"] = 0.0
        sup_base["rejected_kg"] = 0.0
        sup_base["on_time_supply_pct"] = 0.0
        sup_base["avg_lead_time_days"] = 0.0
        sup_base["rejection_rate_pct"] = 0.0
        sup_base["score"] = 0.0
        sup_base["tier"] = "No Activity"
        return sup_base

    log_df["on_time"] = (log_df["actual_date"] <= log_df["expected_date"]).astype(float)

    agg = log_df.groupby("supplier_pk", as_index=False).agg(
        deliveries=("on_time", "count"),
        on_time_supply_pct=("on_time", lambda x: float(np.mean(x) * 100.0)),
        avg_lead_time_days=("lead_time_days", "mean"),
        ordered_kg=("ordered_kg", "sum"),
        accepted_kg=("accepted_kg", "sum"),
        rejected_kg=("rejected_kg", "sum"),
    )

    merged = sup_base.merge(agg, on="supplier_pk", how="left").fillna(
        {
            "deliveries": 0,
            "on_time_supply_pct": 100.0,
            "avg_lead_time_days": 0.0,
            "ordered_kg": 0.0,
            "accepted_kg": 0.0,
            "rejected_kg": 0.0,
        }
    )

    ordered_arr = np.maximum(merged["ordered_kg"].to_numpy(dtype=float), 1.0)
    rej_rate = np.where(
        merged["ordered_kg"].to_numpy(dtype=float) > 0,
        (merged["rejected_kg"].to_numpy(dtype=float) / ordered_arr) * 100.0,
        0.0,
    )
    merged["rejection_rate_pct"] = np.round(rej_rate, 2)
    merged["on_time_supply_pct"] = merged["on_time_supply_pct"].round(1)
    merged["avg_lead_time_days"] = merged["avg_lead_time_days"].round(2)

    # Composite Score out of 100: 50% on-time + 30% speed (lead time) + 20% quality (low rejection)
    speed_score = np.clip(100.0 - merged["avg_lead_time_days"].to_numpy(dtype=float) * 7.5, 0.0, 100.0)
    quality_score = np.clip(100.0 - merged["rejection_rate_pct"].to_numpy(dtype=float) * 12.0, 0.0, 100.0)
    raw_score = (
        0.50 * merged["on_time_supply_pct"].to_numpy(dtype=float)
        + 0.30 * speed_score
        + 0.20 * quality_score
    )
    merged["score"] = np.round(np.clip(raw_score, 0.0, 100.0), 1)
    merged["tier"] = np.where(
        merged["score"] >= 85.0,
        "Gold",
        np.where(merged["score"] >= 70.0, "Silver", "Watchlist"),
    )
    return merged.sort_values("score", ascending=False).reset_index(drop=True)
