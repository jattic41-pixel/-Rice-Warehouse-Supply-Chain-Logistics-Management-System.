"""Analytics (Plotly + Pandas/NumPy), Date-Filtered Reports (CSV/Excel), and Public Web Intel."""

from __future__ import annotations

from datetime import date, timedelta

import plotly.graph_objects as go
from nicegui import ui

from analytics import (
    compute_delivery_analytics,
    compute_inventory_turnover,
    compute_order_frequency,
    compute_supplier_performance,
)
from reports import (
    build_delivery_report,
    build_supplier_report,
    build_warehouse_report,
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
)
from scraping import get_web_intel


def _styled_layout(title: str) -> dict:
    return {
        "title": {"text": title, "font": {"size": 14, "color": "#1B4332"}},
        "paper_bgcolor": "#FFFDF7",
        "plot_bgcolor": "#FAF7EE",
        "font": {"color": "#162920", "size": 11},
        "margin": {"l": 46, "r": 18, "t": 44, "b": 42},
    }


def build_analytics_page() -> None:
    """Render Pandas/NumPy analytics charts, date-filtered CSV/Excel reports, and web intel."""
    delivery = compute_delivery_analytics()
    turnover = compute_inventory_turnover()
    freq = compute_order_frequency()
    sup_df = compute_supplier_performance()

    with ui.column().classes("w-full gap-4"):
        # KPI Summary Strip
        with ui.element("div").classes("rr-panel-green p-5"):
            ui.label("ANALYTICS & LOGISTICS INTELLIGENCE (PANDAS + NUMPY)").classes(
                "text-xs font-bold tracking-widest text-[#D4A373]"
            )
            with ui.row().classes("w-full justify-between flex-wrap gap-6 mt-2"):
                for label, val in [
                    ("Avg Delivery Time", f"{delivery['avg_delivery_days']:.2f} days (P95: {delivery['p95_delivery_days']:.1f}d)"),
                    ("On-Time Delivery", f"{delivery['on_time_pct']:.1f}% ({delivery['delivered_orders']} delivered)"),
                    ("6-Mo Rice Inflow / Outflow", f"{turnover['total_inflow_kg']:,.0f} / {turnover['total_outflow_kg']:,.0f} kg"),
                    ("Stock Turnover Ratio", f"{turnover['overall_turnover_ratio']:.2f}x"),
                    ("Mean Order Size", f"{freq['mean_order_kg']:,.0f} kg (±{freq['std_order_kg']:,.0f})"),
                ]:
                    with ui.column().classes("gap-0"):
                        ui.label(label).classes("text-[11px] uppercase text-[#D4A373] font-semibold")
                        ui.label(val).classes("rr-mono text-base font-bold text-[#FAF3E0]")

        # Plotly Charts Grid
        with ui.row().classes("w-full gap-4 flex-wrap"):
            # Chart 1: Monthly Rice Inflow vs Outflow
            with ui.element("div").classes("rr-panel p-3 flex-1 min-w-[320px]"):
                mf = turnover["monthly_flow"]
                fig1 = go.Figure()
                if not mf.empty:
                    fig1.add_trace(go.Bar(name="Inflow (kg)", x=mf["month"], y=mf["Inflow"], marker_color="#1B4332"))
                    fig1.add_trace(go.Bar(name="Outflow (kg)", x=mf["month"], y=mf["Outflow"], marker_color="#D4A373"))
                fig1.update_layout(**_styled_layout("Monthly Rice Inflow vs Outflow (kg)"), barmode="group", height=300)
                ui.plotly(fig1).classes("w-full")

            # Chart 2: Monthly Order Frequency
            with ui.element("div").classes("rr-panel p-3 flex-1 min-w-[320px]"):
                bm = freq["by_month"]
                fig2 = go.Figure()
                if not bm.empty:
                    fig2.add_trace(
                        go.Scatter(
                            x=bm["month"],
                            y=bm["order_count"],
                            mode="lines+markers",
                            name="Orders",
                            line={"color": "#1B4332", "width": 3},
                            marker={"color": "#D4A373", "size": 9},
                        )
                    )
                fig2.update_layout(**_styled_layout("Order Frequency by Month"), height=300)
                ui.plotly(fig2).classes("w-full")

        with ui.row().classes("w-full gap-4 flex-wrap"):
            # Chart 3: Top Customers by Rice Volume
            with ui.element("div").classes("rr-panel p-3 flex-1 min-w-[320px]"):
                bc = freq["by_customer"].head(10) if not freq["by_customer"].empty else freq["by_customer"]
                fig3 = go.Figure()
                if not bc.empty:
                    fig3.add_trace(
                        go.Bar(
                            x=bc["total_kg"],
                            y=bc["customer_name"],
                            orientation="h",
                            marker_color="#2D6A4F",
                        )
                    )
                fig3.update_layout(**_styled_layout("Top 10 Customers by Rice Ordered (kg)"), height=320, yaxis={"autorange": "reversed"})
                ui.plotly(fig3).classes("w-full")

            # Chart 4: Supplier Score out of 100
            with ui.element("div").classes("rr-panel p-3 flex-1 min-w-[320px]"):
                fig4 = go.Figure()
                if not sup_df.empty:
                    fig4.add_trace(
                        go.Bar(
                            x=sup_df["mill_name"],
                            y=sup_df["score"],
                            marker_color=["#1B4332" if s >= 85 else "#D4A373" for s in sup_df["score"]],
                        )
                    )
                fig4.update_layout(**_styled_layout("Supplier Performance Score (/100)"), height=320, yaxis={"range": [0, 105]})
                ui.plotly(fig4).classes("w-full")

        # Date-Filtered Reports Section (On-screen preview + CSV & Excel download)
        with ui.element("div").classes("rr-panel p-5"):
            ui.label("Date-Filtered Reports & Downloads").classes("rr-serif text-xl font-bold text-[#1B4332]")
            ui.label("Preview Warehouse-wise, Supplier-wise, or Delivery Performance reports and export to CSV or Excel (.xlsx).").classes(
                "text-xs text-[#52635A] mb-3"
            )

            today = date.today()
            with ui.row().classes("items-end gap-3 flex-wrap mb-3"):
                rep_type = ui.select(
                    {
                        "warehouse": "Warehouse-wise Stock & Turnover Report",
                        "supplier": "Supplier-wise Mill Scorecard Report",
                        "delivery": "Delivery Performance Report",
                    },
                    value="warehouse",
                    label="Report Type",
                ).classes("w-72")
                start_in = ui.input("Start Date (YYYY-MM-DD)", value=(today - timedelta(days=180)).isoformat()).classes("w-44")
                end_in = ui.input("End Date (YYYY-MM-DD)", value=today.isoformat()).classes("w-44")

                preview_box = ui.column().classes("w-full")

                def _generate_df():
                    sd = date.fromisoformat((start_in.value or "").strip()) if (start_in.value or "").strip() else None
                    ed = date.fromisoformat((end_in.value or "").strip()) if (end_in.value or "").strip() else None
                    if sd and ed and sd > ed:
                        raise ValueError("Start Date cannot be after End Date.")
                    kind = rep_type.value or "warehouse"
                    if kind == "warehouse":
                        return build_warehouse_report(sd, ed), "Warehouse_Report", "RiceRoute Warehouse Report"
                    if kind == "supplier":
                        return build_supplier_report(sd, ed), "Supplier_Report", "RiceRoute Supplier Report"
                    return build_delivery_report(sd, ed), "Delivery_Report", "RiceRoute Delivery Performance Report"

                def preview_report() -> None:
                    preview_box.clear()
                    try:
                        df, _, title = _generate_df()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")
                        return
                    with preview_box:
                        ui.label(f"{title} ({len(df)} rows)").classes("text-xs font-bold text-[#2D6A4F] mb-2")
                        cols = [{"name": c, "label": c, "field": c, "sortable": True} for c in df.columns]
                        rows = df.head(100).to_dict(orient="records")
                        ui.table(columns=cols, rows=rows, pagination=10).classes("w-full")

                def download_csv() -> None:
                    try:
                        df, fname, _ = _generate_df()
                        ui.download(dataframe_to_csv_bytes(df), filename=f"{fname}.csv")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                def download_xlsx() -> None:
                    try:
                        df, fname, title = _generate_df()
                        ui.download(dataframe_to_excel_bytes(df, sheet_name=fname, title=title), filename=f"{fname}.xlsx")
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                ui.button("Preview Report", icon="table_view", on_click=preview_report).props("unelevated color=green-9")
                ui.button("Download CSV", icon="download", on_click=download_csv).props("outline color=green-9")
                ui.button("Download Excel (.xlsx)", icon="grid_on", on_click=download_xlsx).props("unelevated color=amber-9")

            preview_report()

        # Public Web Data Section (Robots.txt + Rate Limit + Cache + Labeled Offline Sample)
        with ui.element("div").classes("rr-panel p-5"):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mb-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Public Web Data: Rice Grain & India Logistics Bulletins").classes(
                        "rr-serif text-xl font-bold text-[#1B4332]"
                    )
                    ui.label(
                        "Configured in scraping/config.json · Checks robots.txt · Rate-limited & cached · Offline samples clearly labeled."
                    ).classes("text-xs text-[#52635A]")
                web_box = ui.column().classes("w-full gap-3")

                def load_web_panel(force_refresh: bool = False, offline_only: bool = False) -> None:
                    web_box.clear()
                    data = get_web_intel(force_refresh=force_refresh, use_offline_only=offline_only)
                    rice = data["rice_details"]
                    updates = data["logistics_updates"]
                    with web_box:
                        source_tag = "OFFLINE SAMPLE DATA" if rice.get("is_offline_sample") else "LIVE PUBLIC SOURCE"
                        tag_cls = "bg-[#F6E7C1] text-[#784F0A]" if rice.get("is_offline_sample") else "bg-[#E3EFE8] text-[#1B4332]"
                        with ui.element("div").classes("p-4 rounded-xl bg-[#FAF7EE] border border-[#E3D5B8]"):
                            with ui.row().classes("items-center justify-between flex-wrap gap-2 mb-1"):
                                ui.label(rice["title"]).classes("font-bold text-sm text-[#1B4332]")
                                ui.label(f"{source_tag}{' (Cached)' if data.get('from_cache') else ''}").classes(
                                    f"text-[11px] font-bold px-2.5 py-0.5 rounded-full {tag_cls}"
                                )
                            ui.label(rice["summary"]).classes("text-xs text-[#162920] mb-2")
                            ui.label(rice.get("status_note", rice.get("source_label", ""))).classes(
                                "text-[11px] text-[#52635A] italic"
                            )

                        ui.label(f"India Transport & Grain Updates — {data['logistics_source_label']}").classes(
                            "text-xs font-bold text-[#1B4332] mt-1"
                        )
                        for item in updates:
                            with ui.element("div").classes("p-3 rounded-xl border border-[#E3D5B8] bg-[#FFFDF7]"):
                                ui.label(item["title"]).classes("text-xs font-bold text-[#1B4332]")
                                ui.label(f"{item['published']} · {item['summary']}").classes("text-xs text-[#52635A]")

                with ui.row().classes("gap-2"):
                    ui.button("Fetch Public Web Data", icon="public", on_click=lambda: load_web_panel(True, False)).props(
                        "dense unelevated color=green-9"
                    )
                    ui.button("Show Offline Sample Data", icon="cloud_off", on_click=lambda: load_web_panel(False, True)).props(
                        "dense outline color=amber-9"
                    )

            load_web_panel(force_refresh=False, offline_only=True)
