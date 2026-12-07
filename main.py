"""Main entrypoint for RiceRoute — Rice Warehouse, Supply Chain and Logistics Management System."""

from __future__ import annotations

import os

from ui import run_ui

if __name__ in {"__main__", "__mp_main__"}:
    port = int(os.environ.get("RICEROUTE_PORT", "8080"))
    run_ui(host="0.0.0.0", port=port, reload=False)
