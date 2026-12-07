"""Order Queue view: Conveyor Belt (Normal FIFO deque), Express Lane (heapq), and Status Workbench."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict

from nicegui import ui

from core import ALLOWED_TRANSITIONS, ShipmentStatus, core_registry
from services import (
    create_shipment,
    delete_shipment,
    list_customers,
    list_shipments,
    list_warehouses,
    next_generated_identifiers,
    process_next_queued_order,
    transition_shipment_status,
    update_shipment_details,
)
from ui.components import render_conveyor_sacks_html, render_status_badge


def build_orders_page() -> None:
    """Render conveyor belt queues, express heap lane, order form, and status lifecycle workbench."""
    warehouses = list_warehouses()
    customers = list_customers()
    wh_opts = {w.warehouse_code: f"{w.name} ({w.warehouse_code} · {w.current_stock_kg:,.0f} kg)" for w in warehouses}
    cust_opts = {c.customer_id: f"{c.name} ({c.customer_id} · {c.city})" for c in customers}
    hub_opts = {
        n.node_id: f"{n.city} — {n.name} ({n.node_id})"
        for n in core_registry.network_graph.nodes.values()
    }

    container = ui.column().classes("w-full gap-4")

    def render_all() -> None:
        container.clear()
        express_list = core_registry.order_queues.list_express()
        normal_list = core_registry.order_queues.list_normal()

        with container:
            # Header + Primary Actions
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Rice Order Queue & Dispatch Conveyor").classes("rr-serif text-2xl font-bold text-[#1B4332]")
                    ui.label(
                        "Express Lane uses a min-heap with FIFO tie-breaking; Normal Belt uses a FIFO deque. "
                        "Picking triggers FEFO batch allocation."
                    ).classes("text-xs text-[#52635A]")

                with ui.row().classes("gap-2 flex-wrap"):
                    def on_process_next() -> None:
                        try:
                            picked = process_next_queued_order()
                            if picked is None:
                                ui.notify("Both Express and Normal queues are empty.", type="info")
                            else:
                                ui.notify(
                                    f"Picked {picked['shipment_id']} ({'EXPRESS' if picked['is_express'] else 'NORMAL'}) "
                                    f"using FEFO: {picked['batch_allocations_summary']}",
                                    type="positive",
                                )
                                render_all()
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")

                    ui.button("Process Next Queued Order (FEFO Pick)", icon="play_arrow", on_click=on_process_next).props(
                        "unelevated color=green-9"
                    )
                    ui.button("New Rice Order", icon="add_circle", on_click=open_create_dialog).props(
                        "unelevated color=amber-9"
                    )

            # Express Lane (heapq)
            with ui.element("div").classes("rr-panel p-4"):
                with ui.row().classes("w-full items-center justify-between mb-2"):
                    ui.label(f"⚡ Express Priority Lane (Min-Heap · {len(express_list)} queued)").classes(
                        "font-bold text-base text-[#1B4332]"
                    )
                    ui.label("Processed before normal lane; FIFO tie-breaking").classes("text-xs text-[#52635A]")
                ui.html(
                    f'<div class="rr-express-track">{render_conveyor_sacks_html(express_list, True)}</div>',
                    sanitize=False,
                )

            # Normal Conveyor Belt (deque)
            with ui.element("div").classes("rr-panel p-4"):
                with ui.row().classes("w-full items-center justify-between mb-2"):
                    ui.label(f"🌾 Normal Rice Sack Conveyor Belt (FIFO Deque · {len(normal_list)} queued)").classes(
                        "font-bold text-base text-[#1B4332]"
                    )
                    ui.label("First-In, First-Out standard dispatch").classes("text-xs text-[#52635A]")
                ui.html(
                    f'<div class="rr-conveyor-track">{render_conveyor_sacks_html(normal_list, False)}</div>',
                    sanitize=False,
                )

            # Order & Status Lifecycle Workbench
            with ui.element("div").classes("rr-panel p-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mb-3"):
                    ui.label("Orders & Status Lifecycle Workbench").classes("rr-serif text-lg font-bold text-[#1B4332]")
                    with ui.row().classes("gap-2 flex-wrap items-center"):
                        search_inp = ui.input(placeholder="Search SHP-..., TRK..., customer").props("dense outlined")
                        status_sel = ui.select(
                            ["ALL", *ShipmentStatus.ALL],
                            value="ALL",
                            label="Status Filter",
                        ).props("dense outlined").classes("w-44")

                list_box = ui.column().classes("w-full gap-2")

                def refresh_order_rows() -> None:
                    list_box.clear()
                    rows = list_shipments(
                        search=search_inp.value or "",
                        status_filter=status_sel.value or "ALL",
                        limit=60,
                    )
                    with list_box:
                        if not rows:
                            ui.label("No matching shipments found.").classes("text-sm text-[#52635A] py-4")
                            return
                        for shp in rows:
                            with ui.element("div").classes(
                                "w-full p-3 rounded-xl border border-[#E3D5B8] bg-[#FAF7EE] flex items-center justify-between flex-wrap gap-3"
                            ):
                                with ui.column().classes("gap-0.5 min-w-[240px]"):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.label(shp["shipment_id"]).classes("rr-mono font-bold text-sm text-[#1B4332]")
                                        ui.label(shp["tracking_number"]).classes("rr-mono text-xs text-[#52635A]")
                                        if shp["is_express"]:
                                            ui.label("⚡ EXPRESS").classes(
                                                "text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#D4A373] text-[#0F291E]"
                                            )
                                    ui.label(
                                        f"{shp['quantity_kg']:,.0f} kg Rice · {shp['warehouse_code']} → {shp['destination_hub']} · {shp['customer_name']}"
                                    ).classes("text-xs text-[#162920]")
                                    if shp["batch_allocations_summary"]:
                                        ui.label(f"FEFO: {shp['batch_allocations_summary']}").classes(
                                            "text-[11px] text-[#2D6A4F] font-medium"
                                        )

                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    render_status_badge(shp["status"])
                                    ui.button(
                                        "Manage Status",
                                        icon="sync_alt",
                                        on_click=lambda s=shp: open_status_dialog(s),
                                    ).props("dense outline color=green-9")
                                    ui.button(
                                        "Edit",
                                        icon="edit",
                                        on_click=lambda s=shp: open_edit_dialog(s),
                                    ).props("dense flat color=amber-9")
                                    ui.button(
                                        icon="delete",
                                        on_click=lambda s=shp: on_delete_shipment(s["shipment_id"]),
                                    ).props("dense flat color=red-8").tooltip("Delete unpicked shipment")

                search_inp.on_value_change(lambda _: refresh_order_rows())
                status_sel.on_value_change(lambda _: refresh_order_rows())
                refresh_order_rows()

    def on_delete_shipment(shipment_id: str) -> None:
        try:
            delete_shipment(shipment_id)
            ui.notify(f"Deleted shipment {shipment_id}.", type="positive")
            render_all()
        except Exception as exc:
            ui.notify(str(exc), type="negative")

    def open_create_dialog() -> None:
        gen_sid, gen_trk = next_generated_identifiers()
        with ui.dialog() as dlg, ui.card().classes("w-[520px] max-w-[95vw] bg-[#FFFDF7]"):
            ui.label("Create New Rice Shipment Order").classes("rr-serif text-lg font-bold text-[#1B4332]")
            sid_in = ui.input("Shipment ID (SHP-YYYY-NNNNNN)", value=gen_sid).classes("w-full")
            trk_in = ui.input("Tracking Number (TRK + 10 chars)", value=gen_trk).classes("w-full")
            cust_in = ui.select(cust_opts, value=next(iter(cust_opts)) if cust_opts else None, label="Customer").classes("w-full")
            wh_in = ui.select(wh_opts, value=next(iter(wh_opts)) if wh_opts else None, label="Origin Warehouse").classes("w-full")
            hub_in = ui.select({"": "Use Customer Default Hub", **hub_opts}, value="", label="Destination Hub Override").classes("w-full")
            qty_in = ui.number("Rice Quantity (kg)", value=500.0, min=1.0, step=50.0).classes("w-full")
            metric_in = ui.select(
                {"distance": "Shortest Distance", "time": "Fastest Transit", "cost": "Cheapest Cost"},
                value="distance",
                label="Dijkstra Route Metric",
            ).classes("w-full")
            exp_sw = ui.switch("Express Priority Lane (Heap Queue)", value=False)
            auto_q_sw = ui.switch("Auto-Enqueue Immediately", value=True)
            note_in = ui.input("Order Notes", value="Standard bagged rice consignment").classes("w-full")

            def submit_create() -> None:
                try:
                    created = create_shipment(
                        shipment_id=sid_in.value or "",
                        tracking_number=trk_in.value or "",
                        customer_id=cust_in.value or "",
                        warehouse_code=wh_in.value or "",
                        destination_hub=hub_in.value or None,
                        quantity_kg=float(qty_in.value or 0),
                        is_express=bool(exp_sw.value),
                        route_metric=metric_in.value or "distance",
                        auto_queue=bool(auto_q_sw.value),
                        notes=note_in.value or "",
                    )
                    dlg.close()
                    ui.notify(f"Order {created['shipment_id']} created ({created['status']}).", type="positive")
                    render_all()
                except Exception as exc:
                    ui.notify(str(exc), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-3"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Create Order", icon="check", on_click=submit_create).props("unelevated color=green-9")
        dlg.open()

    def open_edit_dialog(shp: Dict[str, Any]) -> None:
        with ui.dialog() as dlg, ui.card().classes("w-[480px] max-w-[95vw] bg-[#FFFDF7]"):
            ui.label(f"Edit Shipment {shp['shipment_id']}").classes("rr-serif text-lg font-bold text-[#1B4332]")
            qty_in = ui.number("Rice Quantity (kg)", value=shp["quantity_kg"], min=1.0, step=50.0).classes("w-full")
            metric_in = ui.select(
                {"distance": "Shortest Distance", "time": "Fastest Transit", "cost": "Cheapest Cost"},
                value=shp["route_metric"],
                label="Route Metric",
            ).classes("w-full")
            exp_sw = ui.switch("Express Priority", value=bool(shp["is_express"]))
            exp_date_in = ui.input("Expected Date (YYYY-MM-DD)", value=shp["expected_date"].isoformat()).classes("w-full")
            note_in = ui.input("Notes", value=shp.get("notes", "")).classes("w-full")

            def submit_edit() -> None:
                try:
                    parsed_d = date.fromisoformat((exp_date_in.value or "").strip())
                    update_shipment_details(
                        shp["shipment_id"],
                        quantity_kg=float(qty_in.value or 0),
                        is_express=bool(exp_sw.value),
                        route_metric=metric_in.value or "distance",
                        expected_date=parsed_d,
                        notes=note_in.value or "",
                    )
                    dlg.close()
                    ui.notify(f"Updated {shp['shipment_id']}.", type="positive")
                    render_all()
                except Exception as exc:
                    ui.notify(str(exc), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-3"):
                ui.button("Cancel", on_click=dlg.close).props("flat")
                ui.button("Save Changes", on_click=submit_edit).props("unelevated color=green-9")
        dlg.open()

    def open_status_dialog(shp: Dict[str, Any]) -> None:
        current = shp["status"]
        allowed = sorted(ALLOWED_TRANSITIONS.get(current, set()))
        # Include ALL statuses in dropdown so user/reviewer can also test invalid transition rejection!
        all_choices = [s for s in ShipmentStatus.ALL if s != current]
        default_next = allowed[0] if allowed else (all_choices[0] if all_choices else current)

        with ui.dialog() as dlg, ui.card().classes("w-[520px] max-w-[95vw] bg-[#FFFDF7]"):
            ui.label(f"Manage Status: {shp['shipment_id']}").classes("rr-serif text-lg font-bold text-[#1B4332]")
            with ui.row().classes("items-center gap-2 mb-2"):
                ui.label("Current Status:").classes("text-xs font-bold text-[#52635A]")
                render_status_badge(current)
            ui.label(
                f"Valid next statuses: {', '.join(allowed) if allowed else 'None (Terminal status)'}"
            ).classes("text-xs text-[#2D6A4F] font-semibold mb-2")

            next_sel = ui.select(all_choices, value=default_next, label="Target Status (invalid choices are rejected)").classes("w-full")
            loc_in = ui.input("Checkpoint Location (City, State)", value=shp["warehouse_code"]).classes("w-full")
            note_in = ui.input("Status Note", value="").classes("w-full")

            # Show Status History Stack
            stack = core_registry.status_stacks.get(shp["shipment_id"])
            if stack and len(stack) > 0:
                ui.label("Status History Stack (LIFO — Top is Latest)").classes("text-xs font-bold text-[#1B4332] mt-3")
                with ui.column().classes("w-full max-h-40 overflow-y-auto gap-1 p-2 rounded bg-[#FAF3E0]"):
                    for entry in stack.reversed_list():
                        ui.label(
                            f"• {entry.status} @ {entry.changed_at.strftime('%d %b %H:%M')} ({entry.location}) — {entry.note}"
                        ).classes("text-xs text-[#162920]")

            def submit_status() -> None:
                try:
                    updated = transition_shipment_status(
                        shp["shipment_id"],
                        next_sel.value or "",
                        note=note_in.value or "",
                        location=loc_in.value or "",
                    )
                    dlg.close()
                    ui.notify(f"{updated['shipment_id']} moved to {updated['status']}.", type="positive")
                    render_all()
                except Exception as exc:
                    ui.notify(str(exc), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-3"):
                ui.button("Close", on_click=dlg.close).props("flat")
                ui.button("Apply Transition", icon="check", on_click=submit_status).props("unelevated color=green-9")
        dlg.open()

    render_all()
