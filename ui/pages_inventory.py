"""Inventory & Silos view: Single Rice Product editor, Warehouses CRUD, Inbound/Outbound/Transfer, FEFO batches, and Ledger."""

from __future__ import annotations

from datetime import date, timedelta

from nicegui import ui

from services import (
    create_warehouse,
    delete_warehouse,
    get_inventory_alerts,
    get_or_create_rice_product,
    list_batches,
    list_movements,
    list_suppliers,
    list_warehouses,
    record_inbound_rice,
    record_outbound_dispatch,
    transfer_between_warehouses,
    update_rice_product,
    update_warehouse,
)


def build_inventory_page() -> None:
    """Render rice inventory, warehouses, stock movements, and FEFO batches."""
    container = ui.column().classes("w-full gap-4")

    def render_all() -> None:
        container.clear()
        product = get_or_create_rice_product()
        warehouses = list_warehouses()
        suppliers = list_suppliers()
        alerts = get_inventory_alerts(near_expiry_days=30)
        batches = list_batches()
        movements = list_movements(limit=120)

        wh_opts = {w.warehouse_code: f"{w.name} ({w.warehouse_code})" for w in warehouses}
        sup_opts = {s.supplier_id: f"{s.mill_name} ({s.supplier_id})" for s in suppliers}

        # Dialog helpers bound to current render_all
        def open_product_dialog(prod) -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[480px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label("Edit Single Rice Product Record").classes("rr-serif text-lg font-bold text-[#1B4332]")
                ui.label("Product Name: Rice · Measurement Unit: kg (fixed by scope)").classes("text-xs text-[#52635A] mb-2")
                code_in = ui.input("Product Code", value=prod.product_code).classes("w-full")
                hsn_in = ui.input("HSN Code", value=prod.hsn_code).classes("w-full")
                price_in = ui.number("Standard Price (INR/kg)", value=prod.standard_price_per_kg_inr, min=1.0).classes("w-full")
                shelf_in = ui.number("Shelf Life (days)", value=prod.shelf_life_days, min=30).classes("w-full")
                temp_in = ui.number("Ideal Temp (°C)", value=prod.ideal_temp_c).classes("w-full")
                hum_in = ui.number("Ideal Humidity (%)", value=prod.ideal_humidity_pct, min=0, max=100).classes("w-full")
                desc_in = ui.textarea("Description", value=prod.description).classes("w-full")

                def save_prod() -> None:
                    try:
                        update_rice_product(
                            product_code=code_in.value or "",
                            hsn_code=hsn_in.value or "1006",
                            standard_price_per_kg_inr=float(price_in.value or 0),
                            shelf_life_days=int(shelf_in.value or 365),
                            ideal_temp_c=float(temp_in.value or 18.0),
                            ideal_humidity_pct=float(hum_in.value or 55.0),
                            description=desc_in.value or "",
                        )
                        dlg.close()
                        ui.notify("Rice product record updated.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Save", on_click=save_prod).props("unelevated color=green-9")
            dlg.open()

        def open_inbound_dialog() -> None:
            today = date.today()
            with ui.dialog() as dlg, ui.card().classes("w-[500px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label("Receive Inbound Rice from Supplier Mill").classes("rr-serif text-lg font-bold text-[#1B4332]")
                wh_in = ui.select(wh_opts, value=next(iter(wh_opts)) if wh_opts else None, label="Target Warehouse").classes("w-full")
                sup_in = ui.select(sup_opts, value=next(iter(sup_opts)) if sup_opts else None, label="Supplier (Rice Mill)").classes("w-full")
                bnum_in = ui.input("Batch Number", value=f"BCH-{today.year}-{len(batches) + 101:04d}").classes("w-full")
                mill_in = ui.input("Milling Date (YYYY-MM-DD)", value=(today - timedelta(days=5)).isoformat()).classes("w-full")
                exp_in = ui.input("Expiry Date (YYYY-MM-DD)", value=(today + timedelta(days=300)).isoformat()).classes("w-full")
                qty_in = ui.number("Accepted Rice Quantity (kg)", value=5000.0, min=1.0, step=100.0).classes("w-full")
                rej_in = ui.number("Quality Rejected (kg)", value=0.0, min=0.0, step=10.0).classes("w-full")
                note_in = ui.input("Ledger Note", value="Inbound mill receipt").classes("w-full")

                def save_inb() -> None:
                    try:
                        record_inbound_rice(
                            warehouse_code=wh_in.value or "",
                            supplier_id=sup_in.value or "",
                            batch_number=bnum_in.value or "",
                            milling_date=date.fromisoformat((mill_in.value or "").strip()),
                            expiry_date=date.fromisoformat((exp_in.value or "").strip()),
                            quantity_kg=float(qty_in.value or 0),
                            rejected_kg=float(rej_in.value or 0),
                            note=note_in.value or "",
                        )
                        dlg.close()
                        ui.notify("Inbound rice batch recorded in warehouse and ledger.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Record Inbound", on_click=save_inb).props("unelevated color=green-9")
            dlg.open()

        def open_outbound_dialog() -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[460px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label("Manual Outbound Dispatch (FEFO)").classes("rr-serif text-lg font-bold text-[#1B4332]")
                wh_in = ui.select(wh_opts, value=next(iter(wh_opts)) if wh_opts else None, label="Source Warehouse").classes("w-full")
                qty_in = ui.number("Dispatch Quantity (kg)", value=500.0, min=1.0, step=50.0).classes("w-full")
                note_in = ui.input("Dispatch Note", value="Direct warehouse dispatch").classes("w-full")

                def save_out() -> None:
                    try:
                        allocs = record_outbound_dispatch(
                            warehouse_code=wh_in.value or "",
                            quantity_kg=float(qty_in.value or 0),
                            note=note_in.value or "",
                        )
                        dlg.close()
                        summary = ", ".join(f"{a.batch_number}:{a.allocated_kg:.0f}kg" for a in allocs)
                        ui.notify(f"Dispatched via FEFO ({summary}).", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Dispatch FEFO", on_click=save_out).props("unelevated color=amber-9")
            dlg.open()

        def open_transfer_dialog() -> None:
            codes = list(wh_opts.keys())
            with ui.dialog() as dlg, ui.card().classes("w-[480px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label("Transfer Rice Between Warehouses").classes("rr-serif text-lg font-bold text-[#1B4332]")
                src_in = ui.select(wh_opts, value=codes[0] if codes else None, label="Source Warehouse (FEFO)").classes("w-full")
                dst_in = ui.select(wh_opts, value=codes[1] if len(codes) > 1 else None, label="Destination Warehouse").classes("w-full")
                qty_in = ui.number("Transfer Quantity (kg)", value=1500.0, min=1.0, step=100.0).classes("w-full")
                note_in = ui.input("Transfer Note", value="Inter-silo stock rebalance").classes("w-full")

                def save_trn() -> None:
                    try:
                        allocs = transfer_between_warehouses(
                            source_warehouse_code=src_in.value or "",
                            dest_warehouse_code=dst_in.value or "",
                            quantity_kg=float(qty_in.value or 0),
                            note=note_in.value or "",
                        )
                        dlg.close()
                        ui.notify(f"Transferred {sum(a.allocated_kg for a in allocs):,.0f} kg using FEFO.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Execute Transfer", on_click=save_trn).props("unelevated color=green-9")
            dlg.open()

        def open_add_warehouse_dialog() -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[480px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label("Add Rice Warehouse").classes("rr-serif text-lg font-bold text-[#1B4332]")
                code_in = ui.input("Warehouse Code (e.g. WH-NAG)", value="WH-NAG").classes("w-full")
                name_in = ui.input("Warehouse Name", value="Nagpur Central Silo").classes("w-full")
                city_in = ui.input("City", value="Nagpur").classes("w-full")
                state_in = ui.input("State", value="Maharashtra").classes("w-full")
                pin_in = ui.input("PIN Code", value="440001").classes("w-full")
                cap_in = ui.number("Capacity (kg)", value=120000.0, min=100.0).classes("w-full")
                reo_in = ui.number("Reorder Level (kg)", value=20000.0, min=0.0).classes("w-full")
                temp_in = ui.number("Storage Temperature (°C)", value=19.0).classes("w-full")
                hum_in = ui.number("Storage Humidity (%)", value=55.0, min=0.0, max=100.0).classes("w-full")

                def save_wh() -> None:
                    try:
                        create_warehouse(
                            warehouse_code=code_in.value or "",
                            name=name_in.value or "",
                            city=city_in.value or "",
                            state=state_in.value or "",
                            pin_code=pin_in.value or "",
                            capacity_kg=float(cap_in.value or 0),
                            reorder_level_kg=float(reo_in.value or 0),
                            temperature_c=float(temp_in.value or 18.0),
                            humidity_pct=float(hum_in.value or 55.0),
                        )
                        dlg.close()
                        ui.notify("Rice warehouse added.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Create Warehouse", on_click=save_wh).props("unelevated color=green-9")
            dlg.open()

        def open_edit_warehouse_dialog(wh) -> None:
            with ui.dialog() as dlg, ui.card().classes("w-[480px] max-w-[95vw] bg-[#FFFDF7]"):
                ui.label(f"Edit {wh.warehouse_code} & Storage Conditions").classes("rr-serif text-lg font-bold text-[#1B4332]")
                name_in = ui.input("Warehouse Name", value=wh.name).classes("w-full")
                city_in = ui.input("City", value=wh.city).classes("w-full")
                state_in = ui.input("State", value=wh.state).classes("w-full")
                pin_in = ui.input("PIN Code", value=wh.pin_code).classes("w-full")
                cap_in = ui.number("Capacity (kg)", value=wh.capacity_kg, min=1.0).classes("w-full")
                reo_in = ui.number("Reorder Level (kg)", value=wh.reorder_level_kg, min=0.0).classes("w-full")
                temp_in = ui.number("Manual Temp (°C)", value=wh.temperature_c).classes("w-full")
                hum_in = ui.number("Manual Humidity (%)", value=wh.humidity_pct, min=0.0, max=100.0).classes("w-full")

                def save_wh_edit() -> None:
                    try:
                        update_warehouse(
                            wh.warehouse_code,
                            name=name_in.value or "",
                            city=city_in.value or "",
                            state=state_in.value or "",
                            pin_code=pin_in.value or "",
                            capacity_kg=float(cap_in.value or 0),
                            reorder_level_kg=float(reo_in.value or 0),
                            temperature_c=float(temp_in.value or 18.0),
                            humidity_pct=float(hum_in.value or 55.0),
                        )
                        dlg.close()
                        ui.notify(f"Updated {wh.warehouse_code}.", type="positive")
                        render_all()
                    except Exception as exc:
                        ui.notify(str(exc), type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-3"):
                    ui.button("Cancel", on_click=dlg.close).props("flat")
                    ui.button("Save Warehouse", on_click=save_wh_edit).props("unelevated color=green-9")
            dlg.open()

        def on_delete_warehouse(code: str) -> None:
            try:
                delete_warehouse(code)
                ui.notify(f"Deleted warehouse {code}.", type="positive")
                render_all()
            except Exception as exc:
                ui.notify(str(exc), type="negative")

        with container:
            # Header + Action buttons
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                with ui.column().classes("gap-0"):
                    ui.label("Rice Warehouses, FEFO Batches & Ledger").classes("rr-serif text-2xl font-bold text-[#1B4332]")
                    ui.label(
                        "Single product: Rice (kg). Stock cannot be negative or exceed capacity; dispatches always consume earliest-expiring batches first."
                    ).classes("text-xs text-[#52635A]")
                with ui.row().classes("gap-2 flex-wrap"):
                    ui.button("Receive Rice (Inbound)", icon="south_west", on_click=open_inbound_dialog).props(
                        "unelevated color=green-9"
                    )
                    ui.button("Dispatch Rice (FEFO)", icon="north_east", on_click=open_outbound_dialog).props(
                        "unelevated color=amber-9"
                    )
                    ui.button("Transfer Between Silos", icon="swap_horiz", on_click=open_transfer_dialog).props(
                        "outline color=green-9"
                    )
                    ui.button("Add Warehouse", icon="add_business", on_click=open_add_warehouse_dialog).props(
                        "outline color=green-9"
                    )

            # Single Rice Product Record card
            with ui.element("div").classes("rr-panel p-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                    with ui.column().classes("gap-0.5"):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("grain").classes("text-[#B87D3B] text-xl")
                            ui.label(f"Product Master: {product.name} ({product.unit}) · {product.product_code}").classes(
                                "font-bold text-base text-[#1B4332]"
                            )
                            ui.label(f"HSN {product.hsn_code}").classes(
                                "rr-mono text-xs px-2 py-0.5 rounded bg-[#EFE8D8] text-[#1B4332]"
                            )
                        ui.label(
                            f"Ref Price: ₹{product.standard_price_per_kg_inr:.2f}/kg · Shelf Life: {product.shelf_life_days} days · "
                            f"Ideal Storage: {product.ideal_temp_c:.1f} °C / {product.ideal_humidity_pct:.0f}% RH"
                        ).classes("text-xs text-[#52635A]")
                        ui.label(product.description).classes("text-xs text-[#162920]")
                    ui.button("Edit Rice Product", icon="edit", on_click=lambda: open_product_dialog(product)).props(
                        "dense outline color=green-9"
                    )

            # Alerts Summary (Low Stock + Near Expiry)
            if alerts["low_stock"] or alerts["near_expiry"] or alerts["expired"]:
                with ui.element("div").classes("rr-panel p-4 border-l-4 border-[#D96B27]"):
                    ui.label("Active Stock & Expiry Alerts").classes("font-bold text-sm text-[#9C3D0C] mb-2")
                    with ui.row().classes("gap-4 flex-wrap"):
                        for ls in alerts["low_stock"]:
                            ui.label(
                                f"⚠ LOW STOCK: {ls['warehouse_code']} ({ls['current_stock_kg']:,.0f} kg ≤ reorder {ls['reorder_level_kg']:,.0f} kg)"
                            ).classes("text-xs font-bold px-3 py-1.5 rounded-lg bg-[#FDE8D7] text-[#9C3D0C]")
                        for ex in alerts["expired"]:
                            ui.label(
                                f"⛔ EXPIRED: {ex['batch_number']} @ {ex['warehouse_code']} ({ex['remaining_kg']:,.0f} kg)"
                            ).classes("text-xs font-bold px-3 py-1.5 rounded-lg bg-[#F8DCDC] text-[#8A1C1C]")
                        for ne in alerts["near_expiry"]:
                            ui.label(
                                f"⏳ NEAR EXPIRY ({ne['days_to_expiry']}d): {ne['batch_number']} @ {ne['warehouse_code']} ({ne['remaining_kg']:,.0f} kg)"
                            ).classes("text-xs font-bold px-3 py-1.5 rounded-lg bg-[#F6E7C1] text-[#784F0A]")

            # Warehouses Grid (with search)
            with ui.element("div").classes("rr-panel p-4"):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mb-3"):
                    ui.label(f"Rice Warehouses ({len(warehouses)})").classes("rr-serif text-lg font-bold text-[#1B4332]")
                    wh_search = ui.input(placeholder="Search warehouse name, code, city...").props("dense outlined")

                wh_box = ui.row().classes("w-full gap-3 flex-wrap")

                def refresh_wh_cards() -> None:
                    wh_box.clear()
                    filtered = list_warehouses(search=wh_search.value or "")
                    with wh_box:
                        for w in filtered:
                            pct = min(100.0, (w.current_stock_kg / max(w.capacity_kg, 1.0)) * 100.0)
                            is_low = w.current_stock_kg <= w.reorder_level_kg
                            border_cls = "border-[#D96B27]" if is_low else "border-[#E3D5B8]"
                            with ui.element("div").classes(
                                f"p-4 rounded-2xl border-2 {border_cls} bg-[#FAF7EE] w-full md:w-[310px]"
                            ):
                                with ui.row().classes("w-full items-start justify-between"):
                                    with ui.column().classes("gap-0"):
                                        ui.label(w.name).classes("font-bold text-sm text-[#1B4332]")
                                        ui.label(f"{w.warehouse_code} · {w.city}, {w.state} ({w.pin_code})").classes(
                                            "text-xs text-[#52635A]"
                                        )
                                    if is_low:
                                        ui.label("⚠ LOW").classes(
                                            "text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#FDE8D7] text-[#9C3D0C]"
                                        )
                                    else:
                                        ui.label("✓ OK").classes(
                                            "text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#E3EFE8] text-[#1B4332]"
                                        )

                                ui.linear_progress(value=pct / 100.0, show_value=False).props(
                                    f"color={'orange-9' if is_low else 'green-9'} rounded"
                                ).classes("my-2")
                                ui.label(
                                    f"Stock: {w.current_stock_kg:,.0f} / {w.capacity_kg:,.0f} kg ({pct:.1f}%) · Reorder: {w.reorder_level_kg:,.0f} kg"
                                ).classes("text-xs font-semibold text-[#162920]")
                                ui.label(
                                    f"Storage (manual): {w.temperature_c:.1f} °C · {w.humidity_pct:.0f}% Humidity"
                                ).classes("text-xs text-[#52635A] mt-1")
                                with ui.row().classes("gap-2 mt-3"):
                                    ui.button(
                                        "Edit / Conditions",
                                        icon="tune",
                                        on_click=lambda wh=w: open_edit_warehouse_dialog(wh),
                                    ).props("dense outline color=green-9")
                                    ui.button(
                                        icon="delete",
                                        on_click=lambda wh=w: on_delete_warehouse(wh.warehouse_code),
                                    ).props("dense flat color=red-8")

                wh_search.on_value_change(lambda _: refresh_wh_cards())
                refresh_wh_cards()

            # FEFO Batches & Movement Ledger tabs
            with ui.element("div").classes("rr-panel p-4"):
                with ui.tabs().classes("text-[#1B4332]") as tabs:
                    t_batches = ui.tab("FEFO Rice Batches", icon="schedule")
                    t_ledger = ui.tab("Stock Movement Ledger", icon="receipt_long")
                with ui.tab_panels(tabs, value=t_batches).classes("w-full bg-transparent"):
                    with ui.tab_panel(t_batches).classes("p-0 pt-3"):
                        batch_cols = [
                            {"name": "batch_number", "label": "Batch #", "field": "batch_number", "sortable": True},
                            {"name": "warehouse_code", "label": "Warehouse", "field": "warehouse_code", "sortable": True},
                            {"name": "supplier_name", "label": "Source Mill", "field": "supplier_name"},
                            {"name": "milling_date", "label": "Milled", "field": "milling_date", "sortable": True},
                            {"name": "expiry_date", "label": "Expires (FEFO)", "field": "expiry_date", "sortable": True},
                            {"name": "remaining_kg", "label": "Remaining (kg)", "field": "remaining_kg", "sortable": True},
                            {"name": "alert", "label": "Expiry Status", "field": "alert"},
                        ]
                        batch_rows = [
                            {
                                "batch_number": b["batch_number"],
                                "warehouse_code": b["warehouse_code"],
                                "supplier_name": b["supplier_name"],
                                "milling_date": b["milling_date"].isoformat(),
                                "expiry_date": b["expiry_date"].isoformat(),
                                "remaining_kg": f"{b['remaining_kg']:,.1f}",
                                "alert": (
                                    "⛔ EXPIRED"
                                    if b["is_expired"]
                                    else (f"⚠ NEAR EXPIRY ({b['days_to_expiry']}d)" if b["is_near_expiry"] else f"✓ {b['days_to_expiry']}d left")
                                ),
                            }
                            for b in batches
                        ]
                        ui.table(columns=batch_cols, rows=batch_rows, pagination=10).classes("w-full")

                    with ui.tab_panel(t_ledger).classes("p-0 pt-3"):
                        led_cols = [
                            {"name": "created_at", "label": "Timestamp", "field": "created_at", "sortable": True},
                            {"name": "movement_type", "label": "Type", "field": "movement_type", "sortable": True},
                            {"name": "warehouse_code", "label": "Warehouse", "field": "warehouse_code"},
                            {"name": "counterpart", "label": "Supplier / Silo", "field": "counterpart"},
                            {"name": "batch_number", "label": "Batch #", "field": "batch_number"},
                            {"name": "expiry_date", "label": "Expiry", "field": "expiry_date"},
                            {"name": "quantity_kg", "label": "Qty (kg)", "field": "quantity_kg"},
                            {"name": "shipment_id", "label": "Shipment", "field": "shipment_id"},
                            {"name": "note", "label": "Note", "field": "note"},
                        ]
                        led_rows = [
                            {
                                "created_at": m["created_at"].strftime("%Y-%m-%d %H:%M"),
                                "movement_type": m["movement_type"],
                                "warehouse_code": m["warehouse_code"],
                                "counterpart": m["counterpart"],
                                "batch_number": m["batch_number"],
                                "expiry_date": m["expiry_date"].isoformat(),
                                "quantity_kg": f"{m['quantity_kg']:,.1f}",
                                "shipment_id": m["shipment_id"],
                                "note": m["note"],
                            }
                            for m in movements
                        ]
                        ui.table(columns=led_cols, rows=led_rows, pagination=12).classes("w-full")

    render_all()
