"""Paddy to Doorstep theme CSS, status metadata (icon + text + color), and UI helpers."""

from __future__ import annotations

from typing import Dict, Tuple

# Status badge metadata: (icon_name, bg_hex, text_hex, border_hex)
STATUS_META: Dict[str, Tuple[str, str, str, str]] = {
    "Placed": ("receipt_long", "#EFE8D8", "#4A3F2B", "#CBBBA0"),
    "Queued": ("conveyor_belt", "#F6E7C1", "#784F0A", "#D4A373"),
    "Picked": ("inventory_2", "#E3EFE8", "#1B4332", "#74A88E"),
    "Packed": ("package_2", "#D8EAD9", "#1B4332", "#528B6D"),
    "Shipped": ("local_shipping", "#DCECF4", "#124559", "#6BA3BE"),
    "In Transit": ("route", "#D4E8DF", "#0F4C3A", "#3E8970"),
    "Delivered": ("verified", "#1B4332", "#FAF3E0", "#1B4332"),
    "Delayed": ("warning_amber", "#FDE8D7", "#9C3D0C", "#E07A3F"),
    "Cancelled": ("cancel", "#F8DCDC", "#8A1C1C", "#C95A5A"),
}

PADDY_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600&display=swap');

:root {
  --paddy-green: #1B4332;
  --paddy-green-deep: #0F291E;
  --paddy-green-soft: #2D6A4F;
  --husk-gold: #D4A373;
  --husk-amber: #B87D3B;
  --warm-cream: #FAF3E0;
  --cream-card: #FFFDF7;
  --cream-border: #E3D5B8;
  --ink-dark: #162920;
  --ink-muted: #52635A;
}

body {
  background: radial-gradient(circle at top right, #F2E8CF 0%, #FAF3E0 48%, #F4EBD5 100%) !important;
  color: var(--ink-dark);
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
  padding-bottom: 96px;
}

.rr-serif {
  font-family: 'Fraunces', Georgia, serif;
}

.rr-mono {
  font-family: 'JetBrains Mono', monospace;
}

.rr-panel {
  background: var(--cream-card);
  border: 1.5px solid var(--cream-border);
  border-radius: 18px;
  box-shadow: 0 8px 24px rgba(27, 67, 50, 0.06);
}

.rr-panel-green {
  background: linear-gradient(135deg, #1B4332 0%, #0F291E 100%);
  color: #FAF3E0;
  border-radius: 18px;
  box-shadow: 0 12px 28px rgba(15, 41, 30, 0.22);
}

.rr-header-ribbon {
  background: rgba(255, 253, 247, 0.9);
  backdrop-filter: blur(10px);
  border-bottom: 1.5px solid var(--cream-border);
}

.rr-dock-wrap {
  position: fixed;
  bottom: 16px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 1200;
  max-width: calc(100vw - 24px);
}

.rr-dock {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  background: rgba(15, 41, 30, 0.94);
  backdrop-filter: blur(12px);
  border: 1.5px solid rgba(212, 163, 115, 0.45);
  border-radius: 999px;
  box-shadow: 0 14px 34px rgba(15, 41, 30, 0.35);
  overflow-x: auto;
}

.rr-dock-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 999px;
  color: #EAE0C8;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
  background: transparent;
  white-space: nowrap;
  transition: all 0.18s ease;
}

.rr-dock-btn:hover {
  background: rgba(212, 163, 115, 0.18);
  color: #FFFDF7;
}

.rr-dock-btn:focus-visible, button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {
  outline: 3px solid #D4A373 !important;
  outline-offset: 2px;
}

.rr-dock-btn.active {
  background: linear-gradient(135deg, #D4A373 0%, #C48B4D 100%);
  color: #0F291E;
  box-shadow: 0 4px 12px rgba(212, 163, 115, 0.38);
}

/* Conveyor belt animation for rice sacks */
.rr-conveyor-track {
  position: relative;
  display: flex;
  gap: 14px;
  overflow-x: auto;
  padding: 18px 16px 26px 16px;
  background: linear-gradient(180deg, #F6EEDB 0%, #EFE2C6 100%);
  border: 2px solid #D4A373;
  border-radius: 16px;
}

.rr-conveyor-track::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 12px;
  background: repeating-linear-gradient(
    90deg,
    #1B4332 0px,
    #1B4332 18px,
    #D4A373 18px,
    #D4A373 36px
  );
  background-size: 36px 12px;
  animation: rr-belt-move 1.8s linear infinite;
}

@keyframes rr-belt-move {
  from { background-position: 0 0; }
  to { background-position: 36px 0; }
}

.rr-sack-card {
  min-width: 196px;
  background: #FFFDF7;
  border: 2px solid #C8A97E;
  border-radius: 18px 18px 14px 14px;
  padding: 12px;
  position: relative;
  box-shadow: 0 6px 14px rgba(27, 67, 50, 0.08);
}

.rr-express-track {
  display: flex;
  gap: 14px;
  overflow-x: auto;
  padding: 16px;
  background: linear-gradient(135deg, #1B4332 0%, #245740 100%);
  border: 2px solid #D4A373;
  border-radius: 16px;
  color: #FAF3E0;
}

.rr-express-sack {
  min-width: 210px;
  background: rgba(255, 253, 247, 0.12);
  border: 1.5px solid #D4A373;
  border-radius: 16px;
  padding: 12px;
  color: #FAF3E0;
}

/* Boarding pass card */
.rr-boarding-pass {
  background: #FFFDF7;
  border: 2px solid #1B4332;
  border-radius: 22px;
  overflow: hidden;
  box-shadow: 0 14px 36px rgba(27, 67, 50, 0.12);
}

.rr-pass-tear {
  border-top: 2px dashed #CBBBA0;
  position: relative;
}

.rr-pass-tear::before, .rr-pass-tear::after {
  content: '';
  position: absolute;
  top: -12px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #FAF3E0;
  border: 2px solid #1B4332;
}

.rr-pass-tear::before { left: -13px; }
.rr-pass-tear::after { right: -13px; }
"""
