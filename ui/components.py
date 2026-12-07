"""Reusable bespoke UI components: status badges, SVG radial rings, conveyor sacks, and boarding pass."""

from __future__ import annotations

import html
from typing import Any, Dict, List

from nicegui import ui

from core import QueuedOrder
from ui.theme import STATUS_META


def status_badge_html(status: str) -> str:
    """Render an accessible status pill with icon + text + color."""
    icon, bg, fg, border = STATUS_META.get(status, ("info", "#EFE8D8", "#1B4332", "#CBBBA0"))
    return (
        f'<span style="display:inline-flex;align-items:center;gap:5px;padding:3px 10px;'
        f'border-radius:999px;background:{bg};color:{fg};border:1px solid {border};'
        f'font-size:12px;font-weight:700;white-space:nowrap;">'
        f'<span class="material-icons" style="font-size:14px;">{html.escape(icon)}</span>'
        f"{html.escape(status)}"
        f"</span>"
    )


def render_status_badge(status: str) -> None:
    """NiceGUI wrapper rendering a status pill with icon, text, and color."""
    ui.html(status_badge_html(status), sanitize=False)


def render_radial_score_ring_svg(score: float, tier: str, size: int = 86) -> str:
    """Create an SVG radial score ring out of 100 for supplier performance."""
    clamped = max(0.0, min(100.0, float(score)))
    radius = 34
    circumference = 2 * 3.14159265 * radius
    offset = circumference * (1.0 - clamped / 100.0)
    color = "#1B4332" if clamped >= 85 else ("#B87D3B" if clamped >= 70 else "#B83B28")
    track_color = "#E8DEC6"

    return f"""
<svg width="{size}" height="{size}" viewBox="0 0 84 84" role="img" aria-label="Supplier score {clamped:.1f} out of 100 ({tier})">
  <circle cx="42" cy="42" r="{radius}" fill="none" stroke="{track_color}" stroke-width="8"/>
  <circle cx="42" cy="42" r="{radius}" fill="none" stroke="{color}" stroke-width="8"
          stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{offset:.2f}"
          transform="rotate(-90 42 42)"/>
  <text x="42" y="40" text-anchor="middle" font-size="15" font-weight="800" fill="#162920">{clamped:.0f}</text>
  <text x="42" y="54" text-anchor="middle" font-size="9" font-weight="700" fill="#52635A">/100</text>
</svg>
"""


def render_conveyor_sacks_html(orders: List[QueuedOrder], is_express: bool) -> str:
    """Render queued orders as rice sacks on either the Express Heap lane or Normal FIFO belt."""
    if not orders:
        empty_text = (
            "No express priority rice orders waiting in heap."
            if is_express
            else "No normal rice orders waiting on conveyor belt."
        )
        return (
            f'<div style="padding:18px;font-size:13px;opacity:0.85;">'
            f"{html.escape(empty_text)}</div>"
        )

    cards: list[str] = []
    for idx, item in enumerate(orders, start=1):
        if is_express:
            cards.append(
                f'<div class="rr-express-sack">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
                f'<span style="font-size:11px;font-weight:800;background:#D4A373;color:#0F291E;padding:2px 8px;border-radius:999px;">'
                f'⚡ EXPRESS #{idx}</span>'
                f'<span class="rr-mono" style="font-size:11px;opacity:0.85;">{html.escape(item.warehouse_code)}</span>'
                f"</div>"
                f'<div class="rr-mono" style="font-weight:700;font-size:13px;">{html.escape(item.shipment_id)}</div>'
                f'<div style="font-size:12px;margin-top:4px;opacity:0.9;">'
                f'<b>{item.quantity_kg:,.0f} kg</b> Rice · {html.escape(item.customer_id)}</div>'
                f'<div style="font-size:11px;margin-top:4px;opacity:0.75;">'
                f'Queued {item.queued_at.strftime("%d %b %H:%M")}</div>'
                f"</div>"
            )
        else:
            cards.append(
                f'<div class="rr-sack-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">'
                f'<span style="font-size:11px;font-weight:800;background:#E8DEC6;color:#1B4332;padding:2px 8px;border-radius:999px;">'
                f'🌾 SACK #{idx}</span>'
                f'<span class="rr-mono" style="font-size:11px;color:#52635A;">{html.escape(item.warehouse_code)}</span>'
                f"</div>"
                f'<div class="rr-mono" style="font-weight:700;font-size:13px;color:#1B4332;">{html.escape(item.shipment_id)}</div>'
                f'<div style="font-size:12px;margin-top:4px;color:#162920;">'
                f'<b>{item.quantity_kg:,.0f} kg</b> Rice · {html.escape(item.customer_id)}</div>'
                f'<div style="font-size:11px;margin-top:4px;color:#52635A;">'
                f'FIFO {item.queued_at.strftime("%d %b %H:%M")}</div>'
                f"</div>"
            )
    return "".join(cards)


def render_boarding_pass_html(shipment: Dict[str, Any]) -> str:
    """Render a boarding-pass style delivery tracking card with journey timeline."""
    badge = status_badge_html(shipment["status"])
    exp_str = shipment["expected_date"].strftime("%d %b %Y") if shipment.get("expected_date") else "-"
    act_str = shipment["actual_date"].strftime("%d %b %Y") if shipment.get("actual_date") else "Pending Delivery"
    lane_badge = (
        '<span style="background:#D4A373;color:#0F291E;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:800;">⚡ EXPRESS</span>'
        if shipment.get("is_express")
        else '<span style="background:#2D6A4F;color:#FAF3E0;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:700;">🌾 STANDARD</span>'
    )

    history = shipment.get("history") or []
    timeline_items: list[str] = []
    for entry in reversed(history):
        icon, bg, fg, border = STATUS_META.get(entry.status, ("circle", "#EFE8D8", "#1B4332", "#CBBBA0"))
        timeline_items.append(
            f'<div style="display:flex;gap:12px;align-items:flex-start;padding:8px 0;border-bottom:1px dashed #EAE0C8;">'
            f'<div style="width:30px;height:30px;border-radius:50%;background:{bg};color:{fg};border:1.5px solid {border};'
            f'display:flex;align-items:center;justify-content:center;flex-shrink:0;">'
            f'<span class="material-icons" style="font-size:16px;">{html.escape(icon)}</span></div>'
            f'<div style="flex:1;">'
            f'<div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;">'
            f'<span style="font-weight:700;color:#162920;">{html.escape(entry.status)}</span>'
            f'<span class="rr-mono" style="font-size:11.5px;color:#52635A;">{entry.changed_at.strftime("%d %b %Y, %H:%M")}</span>'
            f"</div>"
            f'<div style="font-size:12.5px;color:#52635A;">{html.escape(entry.location)} — {html.escape(entry.note)}</div>'
            f"</div></div>"
        )

    return f"""
<div class="rr-boarding-pass">
  <div style="background:linear-gradient(135deg,#1B4332,#0F291E);color:#FAF3E0;padding:18px 24px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
    <div>
      <div style="font-size:11px;letter-spacing:1.4px;text-transform:uppercase;color:#D4A373;font-weight:700;">RICEROUTE INDIA FREIGHT PASS</div>
      <div class="rr-mono" style="font-size:22px;font-weight:800;margin-top:2px;">{html.escape(shipment['tracking_number'])}</div>
      <div class="rr-mono" style="font-size:12px;opacity:0.85;">Shipment: {html.escape(shipment['shipment_id'])}</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
      {lane_badge}
      {badge}
    </div>
  </div>

  <div style="padding:20px 24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:16px;align-items:center;">
    <div>
      <div style="font-size:11px;color:#52635A;text-transform:uppercase;font-weight:700;">Origin Silo</div>
      <div style="font-size:20px;font-weight:800;color:#1B4332;">{html.escape(shipment['warehouse_code'])}</div>
      <div style="font-size:12.5px;color:#52635A;">{html.escape(shipment.get('warehouse_name',''))}</div>
    </div>
    <div>
      <div style="font-size:11px;color:#52635A;text-transform:uppercase;font-weight:700;">Route ({html.escape(shipment.get('route_metric','distance').upper())})</div>
      <div class="rr-mono" style="font-size:12.5px;font-weight:700;color:#162920;">{html.escape(shipment.get('route_path',''))}</div>
      <div style="font-size:12px;color:#52635A;">{shipment.get('route_distance_km',0):.0f} km · {shipment.get('route_hours',0):.1f} hrs · ₹{shipment.get('route_cost_inr',0):,.0f}</div>
    </div>
    <div>
      <div style="font-size:11px;color:#52635A;text-transform:uppercase;font-weight:700;">Destination Hub</div>
      <div style="font-size:20px;font-weight:800;color:#1B4332;">{html.escape(shipment['destination_hub'])}</div>
      <div style="font-size:12.5px;color:#52635A;">{html.escape(shipment.get('customer_name',''))}</div>
    </div>
    <div>
      <div style="font-size:11px;color:#52635A;text-transform:uppercase;font-weight:700;">Consignment</div>
      <div style="font-size:20px;font-weight:800;color:#B87D3B;">{shipment['quantity_kg']:,.0f} kg Rice</div>
      <div style="font-size:12px;color:#52635A;">Expected: <b>{exp_str}</b><br/>Actual: <b>{act_str}</b></div>
    </div>
  </div>

  <div class="rr-pass-tear" style="padding:18px 24px;background:#FFFDF7;">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
      <div style="font-weight:800;color:#1B4332;font-size:14px;">Journey Timeline (Status Stack — Latest First)</div>
      <div style="font-size:12px;color:#52635A;">FEFO Batch: <b>{html.escape(shipment.get('batch_allocations_summary') or 'Awaiting Pick')}</b></div>
    </div>
    {''.join(timeline_items) if timeline_items else '<div style="color:#52635A;font-size:13px;">No status history recorded yet.</div>'}
  </div>
</div>
"""
