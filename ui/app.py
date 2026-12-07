"""Main NiceGUI application shell with floating bottom dock and Ctrl+K command/search palette."""

from __future__ import annotations

from typing import Optional

from nicegui import app, ui

from models import init_db
from services import (
    get_inventory_alerts,
    get_or_create_rice_product,
    list_customers,
    list_shipments,
    list_suppliers,
    list_warehouses,
    rebuild_core_registry,
)
from ui.pages_analytics import build_analytics_page
from ui.pages_home import build_home_page
from ui.pages_inventory import build_inventory_page
from ui.pages_orders import build_orders_page
from ui.pages_partners import build_partners_page
from ui.pages_tracking import build_tracking_page
from ui.theme import PADDY_CSS

NAV_ITEMS = [
    ("home", "Silo Map", "map"),
    ("orders", "Order Queue", "conveyor_belt"),
    ("tracking", "Tracking", "confirmation_number"),
    ("inventory", "Inventory", "warehouse"),
    ("partners", "Partners", "groups"),
    ("analytics", "Analytics & Reports", "insights"),
]


def init_app_state() -> None:
    """Initialize SQLite tables and rebuild CoreRegistry data structures on startup."""
    init_db()
    get_or_create_rice_product()
    rebuild_core_registry()


@ui.page("/")
def index_page() -> None:
    """Main single-page Paddy to Doorstep NiceGUI application."""
    ui.add_head_html(f"<style>{PADDY_CSS}</style>")
    ui.page_title("RiceRoute — India Rice Warehouse & Supply Chain")

    state = {"tab": "home", "tracking_query": ""}
    dock_buttons: dict[str, ui.button] = {}

    # Ctrl+K Search Palette Dialog
    search_dialog = ui.dialog()
    with search_dialog, ui.card().classes("w-[620px] max-w-[95vw] bg-[#FFFDF7] p-4"):
        with ui.row().classes("w-full items-center justify-between mb-2"):
            ui.label("Quick Search & Jump (Ctrl + K)").classes("rr-serif text-lg font-bold text-[#1B4332]")
            ui.button(icon="close", on_click=search_dialog.close).props("flat round dense")
        palette_input = ui.input(
            placeholder="Type tracking # (TRK...), shipment (SHP-...), warehouse, supplier, customer, or page..."
        ).props("outlined dense autofocus").classes("w-full")
        palette_results = ui.column().classes("w-full max-h-80 overflow-y-auto gap-1 mt-3")

        def refresh_palette() -> None:
            q = (palette_input.value or "").strip().lower()
            palette_results.clear()
            with palette_results:
                # 1. Views
                for key, label, icon in NAV_ITEMS:
                    if not q or q in label.lower() or q in key:
                        def go_page(k: str = key) -> None:
                            search_dialog.close()
                            navigate_to(k)

                        with ui.button(on_click=go_page).props("flat align=left").classes(
                            "w-full justify-start text-left text-[#1B4332]"
                        ):
                            ui.icon(icon).classes("mr-2 text-[#B87D3B]")
                            ui.label(f"Go to {label}").classes("font-semibold text-sm")

                if q:
                    # 2. Shipments / Tracking
                    for s in list_shipments(search=q, limit=6):
                        trk = s["tracking_number"]

                        def go_track(t: str = trk) -> None:
                            search_dialog.close()
                            navigate_to("tracking", tracking_query=t)

                        with ui.button(on_click=go_track).props("flat align=left").classes(
                            "w-full justify-start text-left text-[#162920]"
                        ):
                            ui.icon("confirmation_number").classes("mr-2 text-[#1B4332]")
                            ui.label(
                                f"{s['shipment_id']} · {trk} · {s['status']} ({s['quantity_kg']:,.0f} kg)"
                            ).classes("rr-mono text-xs")

                    # 3. Warehouses
                    for w in list_warehouses(search=q)[:4]:
                        def go_inv() -> None:
                            search_dialog.close()
                            navigate_to("inventory")

                        with ui.button(on_click=go_inv).props("flat align=left").classes(
                            "w-full justify-start text-left text-[#162920]"
                        ):
                            ui.icon("warehouse").classes("mr-2 text-[#2D6A4F]")
                            ui.label(f"{w.warehouse_code} — {w.name} ({w.city})").classes("text-xs font-semibold")

                    # 4. Suppliers & Customers
                    for sup in list_suppliers(search=q)[:4]:
                        def go_par() -> None:
                            search_dialog.close()
                            navigate_to("partners")

                        with ui.button(on_click=go_par).props("flat align=left").classes(
                            "w-full justify-start text-left text-[#162920]"
                        ):
                            ui.icon("agriculture").classes("mr-2 text-[#B87D3B]")
                            ui.label(f"{sup.supplier_id} — {sup.mill_name} ({sup.city})").classes("text-xs")

                    for cus in list_customers(search=q)[:4]:
                        def go_cus() -> None:
                            search_dialog.close()
                            navigate_to("partners")

                        with ui.button(on_click=go_cus).props("flat align=left").classes(
                            "w-full justify-start text-left text-[#162920]"
                        ):
                            ui.icon("storefront").classes("mr-2 text-[#1B4332]")
                            ui.label(f"{cus.customer_id} — {cus.name} ({cus.city})").classes("text-xs")

        palette_input.on_value_change(lambda _: refresh_palette())

    def open_search_palette() -> None:
        palette_input.value = ""
        refresh_palette()
        search_dialog.open()

    def handle_key(e) -> None:
        if e.action.keydown and e.key.lower() == "k" and (e.modifiers.ctrl or e.modifiers.meta):
            open_search_palette()

    ui.keyboard(on_key=handle_key, ignore=[])

    # Top Header Ribbon (no sidebar!)
    alerts = get_inventory_alerts(near_expiry_days=30)
    alert_total = len(alerts["low_stock"]) + len(alerts["near_expiry"]) + len(alerts["expired"])

    with ui.element("header").classes("rr-header-ribbon sticky top-0 z-50 w-full px-4 py-2.5"):
        with ui.row().classes("max-w-[1380px] mx-auto w-full items-center justify-between gap-3 flex-wrap"):
            with ui.row().classes("items-center gap-2.5 cursor-pointer").on("click", lambda: navigate_to("home")):
                with ui.element("div").classes(
                    "w-9 h-9 rounded-xl bg-[#1B4332] flex items-center justify-center text-[#D4A373]"
                ):
                    ui.icon("grass").classes("text-xl")
                with ui.column().classes("gap-0"):
                    with ui.row().classes("items-center gap-2"):
                        ui.label("RiceRoute").classes("rr-serif text-xl font-bold text-[#1B4332] leading-none")
                        ui.label("INDIA").classes(
                            "text-[10px] font-extrabold tracking-widest px-2 py-0.5 rounded-full bg-[#D4A373] text-[#0F291E]"
                        )
                    ui.label("Paddy to Doorstep · Rice Supply Chain (kg)").classes("text-[11px] text-[#52635A]")

            with ui.row().classes("items-center gap-2 flex-wrap"):
                if alert_total > 0:
                    ui.button(
                        f"{alert_total} Stock/Expiry Alert(s)",
                        icon="warning_amber",
                        on_click=lambda: navigate_to("inventory"),
                    ).props("dense unelevated color=orange-9 rounded")
                ui.button(
                    "Search (Ctrl+K)",
                    icon="search",
                    on_click=open_search_palette,
                ).props("dense outline color=green-9 rounded").classes("px-3")

    # Main Content Container
    content_area = ui.column().classes("max-w-[1380px] mx-auto w-full px-4 pt-4 gap-4")

    def update_dock_styles(active_tab: str) -> None:
        for key, btn in dock_buttons.items():
            if key == active_tab:
                btn.classes(add="active")
            else:
                btn.classes(remove="active")

    def navigate_to(tab: str, tracking_query: Optional[str] = None) -> None:
        state["tab"] = tab
        if tracking_query is not None:
            state["tracking_query"] = tracking_query
        update_dock_styles(tab)
        content_area.clear()
        with content_area:
            if tab == "home":
                build_home_page(navigate_to)
            elif tab == "orders":
                build_orders_page()
            elif tab == "tracking":
                build_tracking_page(initial_tracking=state["tracking_query"])
            elif tab == "inventory":
                build_inventory_page()
            elif tab == "partners":
                build_partners_page()
            elif tab == "analytics":
                build_analytics_page()

    # Floating Bottom Dock
    with ui.element("nav").classes("rr-dock-wrap").props('aria-label="Primary Navigation"'):
        with ui.element("div").classes("rr-dock"):
            for key, label, icon in NAV_ITEMS:
                btn = (
                    ui.button(label, icon=icon, on_click=lambda k=key: navigate_to(k))
                    .props("flat no-caps")
                    .classes("rr-dock-btn")
                )
                dock_buttons[key] = btn

    navigate_to("home")


def run_ui(host: str = "0.0.0.0", port: int = 8080, reload: bool = False) -> None:
    """Register startup hook and launch NiceGUI server."""
    app.on_startup(init_app_state)
    ui.run(
        title="RiceRoute — India Rice Warehouse & Logistics",
        host=host,
        port=port,
        reload=reload,
        show=False,
    )
