"""Home view: Animated India Rice Silo SVG Map, Dijkstra Route & BFS Explorer, and Alerts."""

from __future__ import annotations

from typing import Callable

from nicegui import ui

from analytics import compute_delivery_analytics
from core import core_registry
from services import get_inventory_alerts, list_shipments, list_warehouses
from ui.svg_map import render_india_logistics_svg


def build_home_page(navigate_to: Callable[[str], None]) -> None:
    """Render the Paddy-to-Doorstep home command canvas."""
    warehouses = list_warehouses()
    alerts = get_inventory_alerts(near_expiry_days=30)
    delivery = compute_delivery_analytics()
    active_shipments = [
        s for s in list_shipments(limit=30)
        if s["status"] in ("Shipped", "In Transit", "Packed")
    ]
    exp_q, norm_q = core_registry.order_queues.counts()
    total_stock_kg = sum(w.current_stock_kg for w in warehouses)
    total_cap_kg = sum(w.capacity_kg for w in warehouses)

    state = {
        "origin": warehouses[0].warehouse_code if warehouses else "WH-LDH",
        "dest": "HUB-BOM",
        "metric": "distance",
        "max_hops": 2,
    }

    # Top hero ribbon with crisp metrics (no sidebar-and-cards clutter)
    with ui.element("div").classes("rr-panel-green p-5 mb-4"):
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-4"):
            with ui.column().classes("gap-1"):
                ui.label("PADDY TO DOORSTEP · INDIA RICE NETWORK").classes(
                    "text-xs font-bold tracking-widest text-[#D4A373]"
                )
                ui.label("National Rice Silo").classes(
                    "rr-serif text-2xl font-bold text-[#FAF3E0]"
                )
                ui.label(
                    "Product: Rice (kg only) · 6 Silo Warehouses · 8 Delivery Hubs · Simulated Truck Animation"
                ).classes("text-xs text-[#EAE0C8]")

            with ui.row().classes("gap-6 flex-wrap items-center"):
                for label, val in [
                    ("Total Rice Stock", f"{total_stock_kg:,.0f} kg"),
                    ("Network Capacity", f"{(total_stock_kg / max(total_cap_kg, 1) * 100):.1f}%"),
                    ("Queued (Exp / Norm)", f"{exp_q} / {norm_q}"),
                    ("On-Time Delivery", f"{delivery['on_time_pct']:.1f}%"),
                ]:
                    with ui.column().classes("gap-0"):
                        ui.label(label).classes("text-[11px] uppercase tracking-wider text-[#D4A373] font-semibold")
                        ui.label(val).classes("rr-mono text-lg font-bold text-[#FAF3E0]")

    # Alerts strip
    low_cnt = len(alerts["low_stock"])
    near_cnt = len(alerts["near_expiry"]) + len(alerts["expired"])
    stor_cnt = len(alerts["storage_alerts"])
    if low_cnt or near_cnt or stor_cnt:
        with ui.element("div").classes("rr-panel p-3 mb-4 border-l-4 border-[#D96B27]"):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.icon("warning_amber").classes("text-[#D96B27] text-xl")
                    if low_cnt:
                        names = ", ".join(x["warehouse_code"] for x in alerts["low_stock"])
                        ui.label(f"Low Stock Alert ({names})").classes(
                            "text-sm font-bold text-[#9C3D0C]"
                        )
                    if near_cnt:
                        ui.label(f"· {near_cnt} Near-Expiry / Expired Rice Batch(es)").classes(
                            "text-sm font-semibold text-[#784F0A]"
                        )
                    if stor_cnt:
                        s_names = ", ".join(x["warehouse_code"] for x in alerts["storage_alerts"])
                        ui.label(f"· Storage Condition Check ({s_names})").classes(
                            "text-sm font-semibold text-[#52635A]"
                        )
                ui.button("Inspect Inventory & FEFO", icon="warehouse", on_click=lambda: navigate_to("inventory")).props(
                    "dense unelevated color=amber-9"
                )

    # Main split canvas: Animated India SVG Map (left) + Dijkstra & BFS Explorer (right)
    with ui.row().classes("w-full items-start gap-4 flex-wrap lg:flex-nowrap"):
        map_panel = ui.element("div").classes("rr-panel p-4 flex-1 min-w-[320px]")

        with ui.element("div").classes("rr-panel p-5 w-full lg:w-[390px] flex-shrink-0"):
            ui.label("Route & Reachability Explorer").classes("rr-serif text-lg font-bold text-[#1B4332]")
            ui.label("Compute optimal India rice routes via Dijkstra & reachable hubs via BFS.").classes(
                "text-xs text-[#52635A] mb-3"
            )

            wh_options = {
                n.node_id: f"{n.city} ({n.node_id})"
                for n in core_registry.network_graph.nodes.values()
                if n.node_type == "warehouse"
            }
            all_node_options = {
                n.node_id: f"{n.city} — {n.name} ({n.node_id})"
                for n in core_registry.network_graph.nodes.values()
            }
            if state["origin"] not in wh_options and wh_options:
                state["origin"] = next(iter(wh_options))

            origin_sel = ui.select(wh_options, value=state["origin"], label="Origin Rice Warehouse").classes("w-full mb-2")
            dest_sel = ui.select(all_node_options, value=state["dest"], label="Destination Hub / Silo").classes("w-full mb-2")
            metric_sel = ui.select(
                {"distance": "Shortest Distance (km)", "time": "Fastest Transit (hrs)", "cost": "Cheapest Freight (INR/ton)"},
                value=state["metric"],
                label="Dijkstra Optimization Metric",
            ).classes("w-full mb-2")
            hops_slider = ui.slider(min=1, max=4, step=1, value=state["max_hops"]).props("label-always color=green-9")
            ui.label("BFS Max Hops for Reachable Hubs").classes("text-xs text-[#52635A] mb-3")

            route_result_box = ui.column().classes("w-full gap-2 mt-2")

            def refresh_map_and_route() -> None:
                origin = origin_sel.value or "WH-LDH"
                dest = dest_sel.value or "HUB-BOM"
                metric = metric_sel.value or "distance"
                hops = int(hops_slider.value or 2)

                route = core_registry.network_graph.dijkstra(origin, dest, metric=metric)
                bfs = core_registry.network_graph.bfs_reachable(origin, max_hops=hops)
                reach_ids = [nid for nid, _ in bfs]

                map_panel.clear()
                with map_panel:
                    with ui.row().classes("w-full items-center justify-between mb-2 flex-wrap gap-2"):
                        ui.label("India Rice Silos & Simulated Freight Corridors").classes(
                            "rr-serif text-base font-bold text-[#1B4332]"
                        )
                        ui.label("SIMULATED LIVE TRANSIT").classes(
                            "text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#EFE8D8] text-[#784F0A]"
                        )
                    ui.html(
                        render_india_logistics_svg(
                            warehouses=warehouses,
                            highlighted_path=route.path if route.found else [],
                            reachable_nodes=reach_ids,
                            active_shipments=active_shipments,
                        ),
                        sanitize=False,
                    )

                route_result_box.clear()
                with route_result_box:
                    if route.found:
                        with ui.element("div").classes("p-3 rounded-xl bg-[#EFE8D8] border border-[#D4A373]"):
                            ui.label("Optimal Dijkstra Path").classes("text-xs font-bold text-[#1B4332] uppercase")
                            ui.label(" → ".join(route.path)).classes("rr-mono text-xs font-bold text-[#0F291E] mt-1")
                            with ui.row().classes("gap-3 mt-2 text-xs font-semibold text-[#162920]"):
                                ui.label(f"📏 {route.total_distance_km:,.0f} km")
                                ui.label(f"⏱ {route.total_hours:.1f} hrs")
                                ui.label(f"₹{route.total_cost_per_ton_inr:,.0f}/ton")
                    else:
                        ui.label("No route found between selected nodes.").classes("text-xs text-red-700 font-bold")

                    with ui.element("div").classes("p-3 rounded-xl bg-[#F6F1E4] border border-[#E3D5B8]"):
                        ui.label(f"BFS Reachable within {hops} hop(s) ({len(bfs)} nodes)").classes(
                            "text-xs font-bold text-[#1B4332] uppercase mb-1"
                        )
                        for nid, hop_d in bfs:
                            node = core_registry.network_graph.nodes.get(nid)
                            if node:
                                ui.label(f"• {hop_d} hop: {node.city} ({nid})").classes("text-xs text-[#162920]")

            for ctrl in (origin_sel, dest_sel, metric_sel, hops_slider):
                ctrl.on_value_change(lambda _: refresh_map_and_route())

            ui.button("Recompute Route & Silos", icon="alt_route", on_click=refresh_map_and_route).props(
                "unelevated color=green-9"
            ).classes("w-full mt-2")

            refresh_map_and_route()
