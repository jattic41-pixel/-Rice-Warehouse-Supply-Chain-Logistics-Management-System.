"""Delivery Tracking view: Regex-validated search by tracking number + Boarding Pass card."""

from __future__ import annotations

from nicegui import ui

from services import list_shipments, lookup_by_tracking
from ui.components import render_boarding_pass_html


def build_tracking_page(initial_tracking: str = "") -> None:
    """Render tracking search and boarding-pass style shipment journey card."""
    samples = list_shipments(limit=6)
    default_trk = initial_tracking or (samples[0]["tracking_number"] if samples else "")

    with ui.column().classes("w-full gap-4"):
        with ui.element("div").classes("rr-panel p-5"):
            ui.label("Rice Delivery Tracking").classes("rr-serif text-2xl font-bold text-[#1B4332]")
            ui.label(
                "Enter a tracking number matching TRK[A-Z0-9]{10} to perform an O(1) dictionary lookup "
                "and inspect its LIFO status history stack."
            ).classes("text-xs text-[#52635A] mb-3")

            with ui.row().classes("w-full items-center gap-3 flex-wrap"):
                trk_input = ui.input(
                    "Tracking Number",
                    value=default_trk,
                    placeholder="e.g. TRK26IND00300",
                ).props("outlined dense").classes("w-72 rr-mono")

                result_box = ui.column().classes("w-full mt-2")

                def do_search(code: str | None = None) -> None:
                    val = (code if code is not None else trk_input.value) or ""
                    trk_input.value = val.strip().upper()
                    result_box.clear()
                    with result_box:
                        try:
                            found = lookup_by_tracking(trk_input.value)
                        except Exception as exc:
                            ui.notify(str(exc), type="negative")
                            with ui.element("div").classes("p-4 rounded-xl bg-[#F8DCDC] border border-[#C95A5A] text-[#8A1C1C]"):
                                ui.label(str(exc)).classes("text-sm font-bold")
                            return

                        if found is None:
                            ui.notify(f"No shipment found for {trk_input.value}.", type="warning")
                            with ui.element("div").classes("p-4 rounded-xl bg-[#F6E7C1] border border-[#D4A373] text-[#784F0A]"):
                                ui.label(f"Tracking number '{trk_input.value}' was not found in the registry.").classes(
                                    "text-sm font-bold"
                                )
                            return

                        ui.html(render_boarding_pass_html(found), sanitize=False)

                ui.button("Track Shipment", icon="search", on_click=lambda: do_search()).props(
                    "unelevated color=green-9"
                )
                trk_input.on("keydown.enter", lambda _: do_search())

            if samples:
                with ui.row().classes("items-center gap-2 flex-wrap mt-3"):
                    ui.label("Quick Lookup:").classes("text-xs font-bold text-[#52635A]")
                    for s in samples[:5]:
                        trk = s["tracking_number"]
                        ui.button(
                            f"{trk} ({s['status']})",
                            on_click=lambda t=trk: do_search(t),
                        ).props("dense outline color=green-9 size=sm")

            if default_trk:
                do_search(default_trk)
