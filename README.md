# RiceRoute — Rice Warehouse, Supply Chain & Logistics Management System

RiceRoute is an India-focused rice supply chain and warehouse management system built with **Python**, **NiceGUI**, **SQLite + SQLAlchemy**, **Pandas + NumPy**, **Plotly**, **BeautifulSoup + feedparser**, and **openpyxl**.

## Scope
- **Single Product:** Rice only, measured strictly in **kilograms (kg)** (with one editable Rice product master record).
- **Warehouses:** Every warehouse is a rice silo storing and moving only rice, with manual temperature (°C) and humidity (%) readings.
- **Geography:** All suppliers (rice mills), warehouses, customers, hubs, and routes are within **India**.

## Folder Structure
- `core/` — Core data structures rebuilt from SQLite on startup:
  - `deque` normal FIFO order queue and `heapq` express order queue with FIFO tie-breaking (`core/queues.py`)
  - `heapq` First-Expiry-First-Out (FEFO) batch selector (`core/inventory_heap.py`)
  - Weighted Indian logistics graph with Dijkstra (shortest, fastest, cheapest) and BFS reachability (`core/graph.py`)
  - Shipment status transition rules and `list`-backed LIFO status history stack (`core/status.py`)
  - `dict` lookups by shipment ID and tracking number (`core/registry.py`)
- `models/` — SQLAlchemy ORM entities and SQLite session setup (`riceroute.db`)
- `validation/` — `re.fullmatch` regex and domain validators with clear error messages
- `services/` — Business logic for master data CRUD, stock/capacity/FEFO rules, shipment lifecycle, and startup rebuild
- `scraping/` — `robots.txt`-checked, rate-limited, cached public web data collector with `scraping/config.json` and clearly labeled offline sample data
- `analytics/` — Pandas and NumPy calculations for delivery times, on-time %, inflow/outflow/turnover, order frequency, and supplier scores (/100)
- `reports/` — Date-filtered warehouse, supplier, and delivery reports with on-screen preview and CSV / styled Excel (`.xlsx`) downloads
- `ui/` — "Paddy to Doorstep" NiceGUI interface (deep green, rice-husk gold, warm cream) featuring an animated India SVG silo & simulated truck map, conveyor-belt order queue, boarding-pass tracking card, radial supplier score rings, floating bottom dock, and `Ctrl+K` quick search
- `tests/` — Pytest suite covering regexes, queues, FEFO, graph algorithms, stock/capacity rules, status transitions, analytics, reports, scraping, and UI navigation

## How to Run

1. Install dependencies (in a virtual environment or system Python 3.11+):
   ```bash
   pip install -r requirements.txt
   ```
2. Seed fictional Indian data (6 warehouses, 10 suppliers, 40 customers, 300 orders over 6 months):
   ```bash
   python seed.py
   ```
3. Start the NiceGUI web application:
   ```bash
   python main.py
   ```
   Open `http://localhost:8080` in your browser (or set `RICEROUTE_PORT=8501` if port 8080 is busy).

## Running Tests
```bash
pytest -v
```
