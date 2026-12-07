"""Partners view: Suppliers (Rice Mills) with SVG Radial Score Rings + Customers CRUD."""

from __future__ import annotations

from nicegui import ui

from analytics import compute_supplier_performance
from core import core_registry
from services import (
    create_customer,
    create_supplier,
    delete_customer,
    delete_supplier,
    list_customers,
    list_suppliers,
    update_customer,
    update_supplier,
)
from ui.components import render_radial_score_ring_svg


def build_partners_page() -> None:
    """Render Suppliers (with radial score rings) and Customers master data management."""
    container = ui.column().classes("w-full gap-4")
    hub_opts = {
        n.node_id: f"{n.city} — {n.name} ({n.node_id})"
        for n in core_registry.network_graph.nodes.values()
        if n.node_type == "hub"
    }

    def render_all() -> None:
        container.clear()
        sup_perf_df = compute_supplier_performance()
        perf_map = {
            row["supplier_id"]: row.to_dict()
            for _, row in sup_perf_df.iterrows()
        } if not sup_perf_df.empty else {}

        def open_add_supplier() -> None:
            existing = list_suppliers()
            next_num = 1001 + len(existing)
            _open_supplier_form(
                title="Add Rice Mill Supplier",
                default_id=f"SUP-{next_num:04d}",
                is_edit=False,
            )

        def open_edit_supplier(sup) -> None:
            _open_supplier_form(title=f"Edit {sup.supplier_id}", supplier=sup, is_edit=True)

        def _open_supplier_form(title: str, supplier=None, default_id: str = "SUP-1011", is_edit: bool = False) -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[500px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label(title).classes("rr-serif text-lg font-bold text-[#1B4332]")
                sid_in = ui.input("Supplier ID (SUP-NNNN)", value=supplier.supplier_id if supplier else default_id).classes("w-full")
                if is_edit:
                    sid_in.props("readonly")
                mill_in = ui.input("Rice Mill Name", value=supplier.mill_name if supplier else "").classes("w-full")
                city_in = ui.input("City", value=supplier.city if supplier else "").classes("w-full")
                state_in = ui.input("State", value=supplier.state if supplier else "").classes("w-full")
                pin_in = ui.input("PIN Code (6 digits)", value=supplier.pin_code if supplier else "141001").classes("w-full")
                gst_in = ui.input("GSTIN (15 chars)", value=supplier.gstin if supplier else "03AABCS1429B1Z5").classes("w-full")
                cp_in = ui.input("Contact Person", value=supplier.contact_person if supplier else "").classes("w-full")
                mob_in = ui.input("Indian Mobile", value=supplier.mobile if supplier else "+91-9876543210").classes("w-full")
                eml_in = ui.input("Email", value=supplier.email if supplier else "mill@riceindia.in").classes("w-full")

                def save() -> None:
                    try:
                        if is_edit:
                            update_supplier(
                                sid_in.value or "",
                                mill_name=mill_in.value or "",
                                city=city_in.value or "",
                                state=state_in.value or "",
                                pin_code=pin_in.value or "",
                                gstin=gst_in.value or "",
                                contact_person=cp_in.value or "",
                                mobile=mob_in.value or "",
                                email=eml_in.value or "",
                            )
                        else:
                            create_supplier(
                                supplier_id=sid_in.value or "",
                                mill_name=mill_in.value or "",
                                city=city_in.value or "",
                                state=state_in.value or "",
                                pin_code=pin_in.value or "",
                                gstin=gst_in.value or "",
                                contact_person=cp_in.value or "",
                                mobile=mob_in.value or "",
                                email=eml_in.value or "",
                            )
                        dlg.close()
                        ui.notify("Supplier saved.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Save Supplier", on_click=save).props("unelevated color=green-9")
            dlg.open()

        def on_delete_supplier(sid: str) -> None:
            try:
                delete_supplier(sid)
                ui.notify(f"Deleted supplier {sid}.", type="positive")
                render_all()
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        def open_add_customer() -> None:
            existing = list_customers()
            next_num = 2001 + len(existing)
            _open_customer_form(title="Add Indian Customer", default_id=f"CUS-{next_num:04d}", is_edit=False)

        def open_edit_customer(cust) -> None:
            _open_customer_form(title=f"Edit {cust.customer_id}", customer=cust, is_edit=True)

        def _open_customer_form(title: str, customer=None, default_id: str = "CUS-2041", is_edit: bool = False) -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[500px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label(title).classes("rr-serif text-lg font-bold text-[#1B4332]")
                cid_in = ui.input("Customer ID (CUS-NNNN)", value=customer.customer_id if customer else default_id).classes("w-full")
                if is_edit:
                    cid_in.props("readonly")
                name_in = ui.input("Customer Name", value=customer.name if customer else "").classes("w-full")
                type_in = ui.select(
                    ["Wholesaler", "Retail Chain", "Institutional Kitchen", "Distributor"],
                    value=customer.business_type if customer else "Wholesaler",
                    label="Business Type",
                ).classes("w-full")
                city_in = ui.input("City", value=customer.city if customer else "").classes("w-full")
                state_in = ui.input("State", value=customer.state if customer else "").classes("w-full")
                hub_in = ui.select(hub_opts, value=customer.hub_node_id if customer else "HUB-DEL", label="Delivery Hub").classes("w-full")
                pin_in = ui.input("PIN Code", value=customer.pin_code if customer else "110001").classes("w-full")
                gst_in = ui.input("GSTIN", value=customer.gstin if customer else "07AABCB1001R1Z2").classes("w-full")
                mob_in = ui.input("Indian Mobile", value=customer.mobile if customer else "+91-9811122334").classes("w-full")
                eml_in = ui.input("Email", value=customer.email if customer else "buyer@riceroute.in").classes("w-full")

                def save() -> None:
                    try:
                        if is_edit:
                            update_customer(
                                cid_in.value or "",
                                name=name_in.value or "",
                                business_type=type_in.value or "Wholesaler",
                                city=city_in.value or "",
                                state=state_in.value or "",
                                hub_node_id=hub_in.value or "HUB-DEL",
                                pin_code=pin_in.value or "",
                                gstin=gst_in.value or "",
                                mobile=mob_in.value or "",
                                email=eml_in.value or "",
                            )
                        else:
                            create_customer(
                                customer_id=cid_in.value or "",
                                name=name_in.value or "",
                                business_type=type_in.value or "Wholesaler",
                                city=city_in.value or "",
                                state=state_in.value or "",
                                hub_node_id=hub_in.value or "HUB-DEL",
                                pin_code=pin_in.value or "",
                                gstin=gst_in.value or "",
                                mobile=mob_in.value or "",
                                email=eml_in.value or "",
                            )
                        dlg.close()
                        ui.notify("Customer saved.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Save Customer", on_click=save).props("unelevated color=green-9")
            dlg.open()

        def on_delete_customer(cid: str) -> None:
            try:
                delete_customer(cid)
                ui.notify(f"Deleted customer {cid}.", type="positive")
                render_all()
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with container:
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Rice Mill Suppliers & Indian Customers").classes("rr-serif text-2xl font-bold text-[#1B4332]")
                    ui.label(
                        "All partners validated against Indian GSTIN, PIN code, +91 mobile, SUP-NNNN / CUS-NNNN, and email formats."
                    ).classes("text-xs text-[#52635A]")
                with ui.row().classes("gap-2"):
                    ui.button("Add Rice Mill Supplier", icon="add_business", on_click=open_add_supplier).props(
                        "unelevated color=green-9"
                    )
                    ui.button("Add Customer", icon="person_add", on_click=open_add_customer).props(
                        "unelevated color=amber-9"
                    )

            with ui.element("div").classes("rr-panel p-4"):
                with ui.tabs().classes("text-[#1B4332]") as tabs:
                    t_sup = ui.tab("Rice Mill Suppliers (Score Rings)", icon="agriculture")
                    t_cus = ui.tab("Customers (India Buyers)", icon="storefront")

                with ui.tab_panels(tabs, value=t_sup).classes("w-full bg-transparent"):
                    # Suppliers Panel
                    with ui.tab_panel(t_sup).classes("p-0 pt-3"):
                        sup_search = ui.input(placeholder="Search supplier ID, mill name, city, GSTIN...").props(
                            "dense outlined"
                        ).classes("w-full md:w-96 mb-3")
                        sup_grid = ui.row().classes("w-full gap-3 flex-wrap")

                        def refresh_sup_grid() -> None:
                            sup_grid.clear()
                            sups = list_suppliers(search=sup_search.value or "")
                            with sup_grid:
                                if not sups:
                                    ui.label("No suppliers match your search.").classes("text-sm text-[#52635A]")
                                    return
                                for s in sups:
                                    metrics = perf_map.get(
                                        s.supplier_id,
                                        {
                                            "score": 100.0,
                                            "tier": "Gold",
                                            "on_time_supply_pct": 100.0,
                                            "avg_lead_time_days": 0.0,
                                            "rejection_rate_pct": 0.0,
                                        },
                                    )
                                    tier = str(metrics["tier"])
                                    tier_badge = (
                                        "🏆 Gold" if tier == "Gold" else ("🥈 Silver" if tier == "Silver" else "⚠ Watchlist")
                                    )
                                    with ui.element("div").classes(
                                        "p-4 rounded-2xl border border-[#E3D5B8] bg-[#FAF7EE] w-full md:w-[375px] flex gap-3 items-center"
                                    ):
                                        ui.html(
                                            render_radial_score_ring_svg(float(metrics["score"]), tier),
                                            sanitize=False,
                                        )
                                        with ui.column().classes("gap-0.5 flex-1"):
                                            with ui.row().classes("w-full items-center justify-between gap-1"):
                                                ui.label(s.supplier_id).classes("rr-mono text-xs font-bold text-[#B87D3B]")
                                                ui.label(tier_badge).classes(
                                                    "text-[11px] font-bold px-2 py-0.5 rounded-full bg-[#EFE8D8] text-[#1B4332]"
                                                )
                                            ui.label(s.mill_name).classes("font-bold text-sm text-[#1B4332]")
                                            ui.label(f"{s.city}, {s.state} - {s.pin_code}").classes("text-xs text-[#52635A]")
                                            ui.label(f"GSTIN: {s.gstin} · {s.mobile}").classes("rr-mono text-[11px] text-[#52635A]")
                                            ui.label(
                                                f"On-Time: {metrics['on_time_supply_pct']:.1f}% · Lead: {metrics['avg_lead_time_days']:.1f}d · Rej: {metrics['rejection_rate_pct']:.2f}%"
                                            ).classes("text-[11px] font-semibold text-[#162920] mt-1")
                                            with ui.row().classes("gap-1 mt-1"):
                                                ui.button("Edit", icon="edit", on_click=lambda sp=s: open_edit_supplier(sp)).props(
                                                    "dense flat color=green-9 size=sm"
                                                )
                                                ui.button(
                                                    icon="delete",
                                                    on_click=lambda sp=s: on_delete_supplier(sp.supplier_id),
                                                ).props("dense flat color=red-8 size=sm")

                        sup_search.on_value_change(lambda _: refresh_sup_grid())
                        refresh_sup_grid()

                    # Customers Panel
                    with ui.tab_panel(t_cus).classes("p-0 pt-3"):
                        cus_search = ui.input(placeholder="Search customer ID, name, city, GSTIN...").props(
                            "dense outlined"
                        ).classes("w-full md:w-96 mb-3")
                        cus_list = ui.column().classes("w-full gap-2")

                        def refresh_cus_list() -> None:
                            cus_list.clear()
                            custs = list_customers(search=cus_search.value or "")
                            with cus_list:
                                if not custs:
                                    ui.label("No customers match your search.").classes("text-sm text-[#52635A]")
                                    return
                                for c in custs:
                                    with ui.element("div").classes(
                                        "p-3 rounded-xl border border-[#E3D5B8] bg-[#FAF7EE] flex items-center justify-between flex-wrap gap-2"
                                    ):
                                        with ui.column().classes("gap-0"):
                                            with ui.row().classes("items-center gap-2"):
                                                ui.label(c.customer_id).classes("rr-mono text-xs font-bold text-[#1B4332]")
                                                ui.label(c.name).classes("font-bold text-sm text-[#162920]")
                                                ui.label(c.business_type).classes(
                                                    "text-[11px] px-2 py-0.5 rounded-full bg-[#EFE8D8] text-[#784F0A] font-semibold"
                                                )
                                            ui.label(
                                                f"{c.city}, {c.state} - {c.pin_code} (Hub: {c.hub_node_id}) · GSTIN: {c.gstin} · {c.mobile} · {c.email}"
                                            ).classes("text-xs text-[#52635A]")
                                        with ui.row().classes("gap-1"):
                                            ui.button("Edit", icon="edit", on_click=lambda cu=c: open_edit_customer(cu)).props(
                                                "dense outline color=green-9 size=sm"
                                            )
                                            ui.button(
                                                icon="delete",
                                                on_click=lambda cu=c: on_delete_customer(cu.customer_id),
                                            ).props("dense flat color=red-8 size=sm")

                        cus_search.on_value_change(lambda _: refresh_cus_list())
                        refresh_cus_list()

    render_all()
