"""Tests for Pandas/NumPy analytics, CSV/Excel report generation, and web scraping fallback/cache."""

import io
from datetime import date, timedelta

import openpyxl
import pytest

from analytics import (
    compute_delivery_analytics,
    compute_inventory_turnover,
    compute_order_frequency,
    compute_supplier_performance,
)
from core import ShipmentStatus, core_registry
from models import configure_database
from models.database import DEFAULT_DB_PATH
from reports import (
    build_delivery_report,
    build_supplier_report,
    build_warehouse_report,
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
)
from scraping import get_web_intel, load_scraping_config
from seed import seed_database


@pytest.fixture()
def seeded_temp_db(tmp_path):
    db_file = tmp_path / "analytics_test.db"
    configure_database(f"sqlite:///{db_file}")
    seed_database(reset=False, db_path=db_file)
    yield db_file
    configure_database(f"sqlite:///{DEFAULT_DB_PATH}")
    core_registry.clear_runtime_indexes()


def test_analytics_metrics_with_seeded_data(seeded_temp_db):
    delivery = compute_delivery_analytics()
    assert delivery["total_orders"] == 300
    assert delivery["delivered_orders"] > 200
    assert 0.0 <= delivery["on_time_pct"] <= 100.0
    assert delivery["avg_delivery_days"] >= 0.0
    assert not delivery["by_warehouse"].empty

    turnover = compute_inventory_turnover()
    assert turnover["total_inflow_kg"] > 0
    assert turnover["total_outflow_kg"] > 0
    assert turnover["total_current_stock_kg"] > 0
    assert turnover["overall_turnover_ratio"] > 0
    assert len(turnover["warehouse_summary"]) == 6

    freq = compute_order_frequency()
    assert freq["mean_order_kg"] > 0
    assert not freq["by_day"].empty
    assert not freq["by_month"].empty
    assert len(freq["by_customer"]) <= 40

    sup_perf = compute_supplier_performance()
    assert len(sup_perf) == 10
    assert (sup_perf["score"] >= 0.0).all() and (sup_perf["score"] <= 100.0).all()
    assert set(["on_time_supply_pct", "avg_lead_time_days", "rejection_rate_pct", "score"]).issubset(
        sup_perf.columns
    )


def test_reports_and_exports(seeded_temp_db):
    today = date.today()
    start = today - timedelta(days=90)

    wh_rep = build_warehouse_report(start_date=start, end_date=today)
    sup_rep = build_supplier_report(start_date=start, end_date=today)
    del_rep = build_delivery_report(start_date=start, end_date=today)

    assert len(wh_rep) == 6
    assert len(sup_rep) == 10
    assert len(del_rep) > 0

    csv_bytes = dataframe_to_csv_bytes(wh_rep)
    assert b"Warehouse Code" in csv_bytes

    xlsx_bytes = dataframe_to_excel_bytes(sup_rep, sheet_name="Suppliers", title="Supplier Report")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb["Suppliers"]
    assert "Supplier Report" in str(ws["A1"].value)
    assert ws["A2"].value == "Supplier ID"


def test_scraping_config_and_offline_fallback():
    cfg = load_scraping_config()
    assert "sources" in cfg and len(cfg["sources"]) >= 2
    assert cfg["min_request_interval_seconds"] >= 1.0

    offline_data = get_web_intel(use_offline_only=True)
    assert offline_data["is_offline_sample"] is True
    assert "OFFLINE SAMPLE" in offline_data["rice_details"]["title"]
    assert len(offline_data["logistics_updates"]) >= 3
    assert all(item["is_offline_sample"] for item in offline_data["logistics_updates"])
