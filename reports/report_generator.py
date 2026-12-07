"""Warehouse-wise, supplier-wise, and delivery performance reports with CSV & Excel export."""

from __future__ import annotations

import io
from datetime import date, datetime
from typing import Optional

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd
from sqlalchemy import select

from analytics import compute_inventory_turnover, compute_supplier_performance
from models import Customer, Shipment, Warehouse, get_session


def build_warehouse_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    """Build warehouse-wise rice stock, capacity, storage condition, and flow report."""
    turnover = compute_inventory_turnover(start_date=start_date, end_date=end_date)
    wh_summary = turnover["warehouse_summary"]
    with get_session() as session:
        warehouses = {w.warehouse_code: w for w in session.execute(select(Warehouse)).scalars().all()}

    if wh_summary.empty:
        return pd.DataFrame(
            columns=[
                "Warehouse Code",
                "Warehouse Name",
                "City",
                "Capacity (kg)",
                "Current Stock (kg)",
                "Utilization (%)",
                "Reorder Level (kg)",
                "Temp (C)",
                "Humidity (%)",
                "Inflow (kg)",
                "Outflow (kg)",
                "Turnover Ratio",
                "Stock Status",
            ]
        )

    rows = []
    for _, r in wh_summary.iterrows():
        wh = warehouses.get(r["warehouse_code"])
        low = r["current_stock_kg"] <= r["reorder_level_kg"]
        rows.append(
            {
                "Warehouse Code": r["warehouse_code"],
                "Warehouse Name": r["warehouse_name"],
                "City": r["city"],
                "Capacity (kg)": round(float(r["capacity_kg"]), 1),
                "Current Stock (kg)": round(float(r["current_stock_kg"]), 1),
                "Utilization (%)": round(float(r.get("utilization_pct", 0.0)), 1),
                "Reorder Level (kg)": round(float(r["reorder_level_kg"]), 1),
                "Temp (C)": wh.temperature_c if wh else 0.0,
                "Humidity (%)": wh.humidity_pct if wh else 0.0,
                "Inflow (kg)": round(float(r["inflow_kg"]), 1),
                "Outflow (kg)": round(float(r["outflow_kg"]), 1),
                "Turnover Ratio": float(r["turnover_ratio"]),
                "Stock Status": "LOW STOCK" if low else "HEALTHY",
            }
        )
    return pd.DataFrame(rows)


def build_supplier_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    """Build supplier-wise rice mill performance report."""
    df = compute_supplier_performance(start_date=start_date, end_date=end_date)
    if df.empty:
        return pd.DataFrame(
            columns=[
                "Supplier ID",
                "Rice Mill Name",
                "City",
                "State",
                "Deliveries",
                "Accepted (kg)",
                "Rejected (kg)",
                "On-Time Supply (%)",
                "Avg Lead Time (days)",
                "Rejection Rate (%)",
                "Score (/100)",
                "Tier",
            ]
        )
    return pd.DataFrame(
        {
            "Supplier ID": df["supplier_id"],
            "Rice Mill Name": df["mill_name"],
            "City": df["city"],
            "State": df["state"],
            "Deliveries": df["deliveries"].astype(int),
            "Accepted (kg)": df["accepted_kg"].round(1),
            "Rejected (kg)": df["rejected_kg"].round(1),
            "On-Time Supply (%)": df["on_time_supply_pct"],
            "Avg Lead Time (days)": df["avg_lead_time_days"],
            "Rejection Rate (%)": df["rejection_rate_pct"],
            "Score (/100)": df["score"],
            "Tier": df["tier"],
        }
    )


def build_delivery_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> pd.DataFrame:
    """Build date-filtered shipment and delivery performance report."""
    with get_session() as session:
        shipments = session.execute(select(Shipment).order_by(Shipment.order_date.desc())).scalars().all()
        warehouses = {w.id: w for w in session.execute(select(Warehouse)).scalars().all()}
        customers = {c.id: c for c in session.execute(select(Customer)).scalars().all()}

    rows = []
    for s in shipments:
        ord_d = s.order_date.date()
        if start_date is not None and ord_d < start_date:
            continue
        if end_date is not None and ord_d > end_date:
            continue
        wh = warehouses.get(s.warehouse_id)
        cust = customers.get(s.customer_id)
        on_time_flag = (
            "On Time"
            if s.actual_date is not None and s.actual_date <= s.expected_date
            else ("Late" if s.actual_date is not None else "Pending")
        )
        rows.append(
            {
                "Shipment ID": s.shipment_id,
                "Tracking Number": s.tracking_number,
                "Order Date": ord_d.isoformat(),
                "Customer": cust.name if cust else "",
                "Warehouse": wh.warehouse_code if wh else "",
                "Destination Hub": s.destination_hub,
                "Quantity (kg)": round(float(s.quantity_kg), 1),
                "Lane": "Express" if s.is_express else "Normal",
                "Status": s.status,
                "Expected Date": s.expected_date.isoformat(),
                "Actual Date": s.actual_date.isoformat() if s.actual_date else "-",
                "SLA Status": on_time_flag,
                "Distance (km)": round(float(s.route_distance_km), 1),
                "Cost (INR)": round(float(s.route_cost_inr), 2),
            }
        )
    return pd.DataFrame(rows)


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize report DataFrame to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Report", title: str = "RiceRoute Report") -> bytes:
    """Serialize report DataFrame to a styled Excel (.xlsx) workbook using openpyxl."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
    title_fill = PatternFill(start_color="D4A373", end_color="D4A373", fill_type="solid")
    header_font = Font(color="FAF3E0", bold=True, size=11)
    title_font = Font(color="1B4332", bold=True, size=13)

    num_cols = max(1, len(df.columns))
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_cols)
    title_cell = ws.cell(row=1, column=1, value=f"{title} — Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    title_cell.font = title_font
    title_cell.fill = title_fill
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24

    for col_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=2, column=col_idx, value=str(col_name))
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 22

    for row_idx, record in enumerate(df.itertuples(index=False), start=3):
        for col_idx, val in enumerate(record, start=1):
            ws.cell(row=row_idx, column=col_idx, value=val)

    for col_idx, col_name in enumerate(df.columns, start=1):
        col_values = [str(col_name)] + [str(v) for v in df[col_name].tolist()] if not df.empty else [str(col_name)]
        width = min(42, max(len(v) for v in col_values) + 4)
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
