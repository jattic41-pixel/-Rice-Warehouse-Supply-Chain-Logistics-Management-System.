"""Animated India SVG Map with rice silos, fill levels, simulated trucks, and Dijkstra routes."""

from __future__ import annotations

import html
from typing import Iterable, List, Optional

from core import core_registry
from models import Warehouse


# Stylized India polygon outline mapped to the 800x900 SVG viewBox
INDIA_OUTLINE_PATH = (
    "M 245,58 L 290,42 L 348,68 L 368,118 L 340,165 L 385,205 L 445,238 "
    "L 525,270 L 585,290 L 665,260 L 725,275 L 710,335 L 655,355 L 625,405 "
    "L 612,455 L 570,485 L 515,525 L 465,575 L 415,645 L 378,735 L 352,825 "
    "L 322,845 L 288,785 L 265,710 L 235,625 L 195,540 L 178,465 L 120,420 "
    "L 105,365 L 152,325 L 145,270 L 185,215 L 215,155 L 222,102 Z"
)


def render_india_logistics_svg(
    warehouses: List[Warehouse],
    highlighted_path: Optional[List[str]] = None,
    reachable_nodes: Optional[Iterable[str]] = None,
    active_shipments: Optional[List[dict]] = None,
) -> str:
    """Build an interactive, animated SVG map of India's rice silos, hubs, and simulated trucks."""
    graph = core_registry.network_graph
    highlight_set = set(highlighted_path or [])
    reachable_set = set(reachable_nodes or [])

    # Highlighted directed edge pairs
    highlight_edges: set[tuple[str, str]] = set()
    if highlighted_path and len(highlighted_path) >= 2:
        for idx in range(len(highlighted_path) - 1):
            a, b = highlighted_path[idx], highlighted_path[idx + 1]
            highlight_edges.add((a, b))
            highlight_edges.add((b, a))

    # Deduplicate undirected edges
    drawn_edges: set[tuple[str, str]] = set()
    edges_svg: list[str] = []
    for src_id, edge_list in graph.adjacency.items():
        for edge in edge_list:
            pair = tuple(sorted((edge.source, edge.target)))
            if pair in drawn_edges:
                continue
            drawn_edges.add(pair)
            n1 = graph.nodes.get(edge.source)
            n2 = graph.nodes.get(edge.target)
            if not n1 or not n2:
                continue
            is_hi = (edge.source, edge.target) in highlight_edges
            stroke = "#D4A373" if is_hi else "#8FA899"
            width = "5.5" if is_hi else "2"
            dash = "none" if is_hi else "6 5"
            opacity = "0.95" if is_hi else "0.55"
            edges_svg.append(
                f'<line x1="{n1.svg_x}" y1="{n1.svg_y}" x2="{n2.svg_x}" y2="{n2.svg_y}" '
                f'stroke="{stroke}" stroke-width="{width}" stroke-dasharray="{dash}" '
                f'stroke-linecap="round" opacity="{opacity}">'
                f'<title>{html.escape(n1.city)} ↔ {html.escape(n2.city)} ({edge.highway}: {edge.distance_km:.0f} km)</title>'
                f"</line>"
            )

    # Animated simulated trucks moving along active corridors
    trucks_svg: list[str] = []
    truck_routes: list[tuple[str, str, str]] = []
    if active_shipments:
        for shp in active_shipments[:6]:
            parts = [p.strip() for p in (shp.get("route_path") or "").split("->") if p.strip()]
            if len(parts) >= 2:
                truck_routes.append((parts[0], parts[-1], shp.get("shipment_id", "SIM")))
    if not truck_routes:
        truck_routes = [
            ("WH-LDH", "HUB-DEL", "SIM-NORTH"),
            ("WH-RPR", "HUB-BOM", "SIM-WEST"),
            ("WH-BZA", "HUB-BLR", "SIM-SOUTH"),
            ("WH-BWN", "HUB-CCU", "SIM-EAST"),
        ]

    for idx, (src_id, dst_id, label) in enumerate(truck_routes):
        route = graph.dijkstra(src_id, dst_id, metric="distance")
        if not route.found or len(route.path) < 2:
            continue
        pts = " ".join(
            f"{'M' if i == 0 else 'L'} {graph.nodes[nid].svg_x},{graph.nodes[nid].svg_y}"
            for i, nid in enumerate(route.path)
            if nid in graph.nodes
        )
        dur = 7 + (idx % 4) * 2
        trucks_svg.append(
            f'<g>'
            f'<path id="trk-path-{idx}" d="{pts}" fill="none" stroke="none" />'
            f'<g>'
            f'<rect x="-11" y="-7" width="22" height="14" rx="4" fill="#1B4332" stroke="#FAF3E0" stroke-width="1.8"/>'
            f'<rect x="5" y="-5" width="7" height="10" rx="2" fill="#D4A373"/>'
            f'<circle cx="-6" cy="8" r="2.6" fill="#0F291E"/>'
            f'<circle cx="6" cy="8" r="2.6" fill="#0F291E"/>'
            f'<animateMotion dur="{dur}s" repeatCount="indefinite" rotate="auto">'
            f'<mpath href="#trk-path-{idx}"/>'
            f'</animateMotion>'
            f'<title>Simulated Truck ({html.escape(label)}): {html.escape(src_id)} → {html.escape(dst_id)}</title>'
            f"</g>"
            f"</g>"
        )

    # Delivery Hub nodes
    hubs_svg: list[str] = []
    for node in graph.nodes.values():
        if node.node_type != "hub":
            continue
        is_hi = node.node_id in highlight_set
        is_reach = node.node_id in reachable_set
        fill = "#D4A373" if is_hi else ("#40916C" if is_reach else "#FFFDF7")
        stroke = "#1B4332"
        r = "10" if is_hi else "7.5"
        hubs_svg.append(
            f'<g transform="translate({node.svg_x},{node.svg_y})">'
            f'<circle r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>'
            f'<text x="12" y="4" font-size="11" font-weight="700" fill="#1B4332" '
            f'style="paint-order:stroke;stroke:#FAF3E0;stroke-width:3px;">{html.escape(node.city)}</text>'
            f'<title>{html.escape(node.name)} ({html.escape(node.node_id)})</title>'
            f"</g>"
        )

    # Warehouse Silo nodes with animated fill level
    silos_svg: list[str] = []
    wh_map = {w.warehouse_code: w for w in warehouses}
    for node in graph.nodes.values():
        if node.node_type != "warehouse":
            continue
        wh = wh_map.get(node.node_id)
        cap = wh.capacity_kg if wh and wh.capacity_kg > 0 else 100000.0
        stock = wh.current_stock_kg if wh else 0.0
        reorder = wh.reorder_level_kg if wh else 0.0
        pct = max(0.0, min(100.0, (stock / cap) * 100.0))
        is_low = wh is not None and stock <= reorder
        is_hi = node.node_id in highlight_set

        silo_w, silo_h = 28, 38
        fill_h = round((pct / 100.0) * (silo_h - 6), 1)
        fill_y = (silo_h / 2) - fill_h - 2
        fill_color = "#D96B27" if is_low else "#2D6A4F"
        ring_color = "#D4A373" if is_hi else ("#D96B27" if is_low else "#1B4332")
        clip_id = f"silo-clip-{node.node_id}"

        pulse_ring = (
            '<circle cx="0" cy="0" r="28" fill="none" stroke="#D96B27" stroke-width="2.5" opacity="0.7">'
            '<animate attributeName="r" values="22;32;22" dur="2.2s" repeatCount="indefinite"/>'
            '<animate attributeName="opacity" values="0.8;0.15;0.8" dur="2.2s" repeatCount="indefinite"/>'
            "</circle>"
            if is_low
            else ""
        )

        temp_hum = f"{wh.temperature_c:.1f}°C · {wh.humidity_pct:.0f}%RH" if wh else ""
        silos_svg.append(
            f'<g transform="translate({node.svg_x},{node.svg_y})">'
            f"{pulse_ring}"
            f'<defs><clipPath id="{clip_id}">'
            f'<rect x="{-silo_w/2}" y="{-silo_h/2 + 4}" width="{silo_w}" height="{silo_h - 4}" rx="5"/>'
            f"</clipPath></defs>"
            # Silo dome roof
            f'<path d="M {-silo_w/2 - 2},{-silo_h/2 + 6} Q 0,{-silo_h/2 - 11} {silo_w/2 + 2},{-silo_h/2 + 6} Z" '
            f'fill="{ring_color}" stroke="#FAF3E0" stroke-width="1.5"/>'
            # Silo body background
            f'<rect x="{-silo_w/2}" y="{-silo_h/2 + 4}" width="{silo_w}" height="{silo_h - 4}" rx="5" '
            f'fill="#FFFDF7" stroke="{ring_color}" stroke-width="2.4"/>'
            # Rice fill level
            f'<rect x="{-silo_w/2}" y="{fill_y}" width="{silo_w}" height="{fill_h + 2}" '
            f'fill="{fill_color}" clip-path="url(#{clip_id})" opacity="0.92"/>'
            # Percentage label inside silo
            f'<text x="0" y="6" text-anchor="middle" font-size="10" font-weight="800" fill="#0F291E" '
            f'style="paint-order:stroke;stroke:#FAF3E0;stroke-width:3px;">{pct:.0f}%</text>'
            # City & stock caption
            f'<text x="0" y="{silo_h/2 + 14}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#1B4332" '
            f'style="paint-order:stroke;stroke:#FAF3E0;stroke-width:3.5px;">{html.escape(node.city)} ({html.escape(node.node_id)})</text>'
            f'<text x="0" y="{silo_h/2 + 27}" text-anchor="middle" font-size="9.5" font-weight="600" fill="#52635A" '
            f'style="paint-order:stroke;stroke:#FAF3E0;stroke-width:3px;">{stock/1000:.1f}t / {cap/1000:.0f}t · {html.escape(temp_hum)}</text>'
            f'<title>{html.escape(node.name)}: {stock:,.0f} kg / {cap:,.0f} kg ({pct:.1f}% full)</title>'
            f"</g>"
        )

    return f"""
<svg viewBox="60 20 700 845" width="100%" style="max-height:560px; display:block;" role="img"
     aria-label="Simulated India Rice Warehouse Silo and Logistics Route Map">
  <defs>
    <linearGradient id="india-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#E7F0E4"/>
      <stop offset="100%" stop-color="#EFE5CD"/>
    </linearGradient>
    <pattern id="paddy-grid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#1B4332" stroke-opacity="0.05" stroke-width="1"/>
    </pattern>
  </defs>

  <rect x="60" y="20" width="700" height="845" rx="22" fill="#FBF7EC" stroke="#E3D5B8" stroke-width="2"/>
  <rect x="60" y="20" width="700" height="845" rx="22" fill="url(#paddy-grid)"/>

  <!-- India landmass silhouette -->
  <path d="{INDIA_OUTLINE_PATH}" fill="url(#india-bg)" stroke="#749B82" stroke-width="3" stroke-linejoin="round"/>

  <!-- Network edges -->
  {''.join(edges_svg)}

  <!-- Delivery hubs -->
  {''.join(hubs_svg)}

  <!-- Simulated moving rice trucks -->
  {''.join(trucks_svg)}

  <!-- Rice silos -->
  {''.join(silos_svg)}

  <!-- Map Legend & Simulated Disclaimer -->
  <g transform="translate(82, 745)">
    <rect x="0" y="0" width="230" height="98" rx="12" fill="#FFFDF7" fill-opacity="0.93" stroke="#D4A373" stroke-width="1.5"/>
    <text x="12" y="20" font-size="11" font-weight="800" fill="#1B4332">SIMULATED NETWORK MAP</text>
    <rect x="12" y="31" width="12" height="14" rx="2" fill="#2D6A4F" stroke="#1B4332"/>
    <text x="30" y="42" font-size="10.5" fill="#162920">Rice Silo (Fill % = Stock/Cap)</text>
    <rect x="12" y="51" width="12" height="14" rx="2" fill="#D96B27" stroke="#9C3D0C"/>
    <text x="30" y="62" font-size="10.5" fill="#9C3D0C">Low Stock Alert (&le; Reorder)</text>
    <rect x="12" y="73" width="14" height="9" rx="2" fill="#1B4332"/>
    <text x="32" y="81" font-size="10.5" fill="#52635A">Moving Truck (Simulated Transit)</text>
  </g>
</svg>
"""
