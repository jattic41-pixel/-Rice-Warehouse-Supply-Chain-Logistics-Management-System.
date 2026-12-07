# RiceRoute — Viva & Oral Exam Notes (Simple Language)

## 1. What does RiceRoute do?
RiceRoute tracks **rice in kilograms (kg)** from Indian rice mills (**suppliers**) into **6 rice warehouses**, and then delivers orders to **40 Indian customers** through **8 regional delivery hubs**.

## 2. Why these Data Structures?
1. **`collections.deque` (Normal Order Queue — FIFO):**
   - Standard orders wait in a conveyor belt queue. The first order placed is the first one picked (`popleft()` in O(1) time).
2. **`heapq` (Express Order Queue with FIFO tie-breaking):**
   - Express orders jump ahead of normal orders using a min-heap keyed by `(priority_rank, sequence_number, shipment_id)`.
   - The increasing `sequence_number` guarantees that if two express orders have the same priority, the earlier one is always processed first (FIFO tie-breaking).
3. **`heapq` (FEFO — First-Expiry-First-Out Batch Selection):**
   - Rice is perishable. Each warehouse keeps a min-heap of active batches sorted by `(expiry_date, milling_date, batch_number)`.
   - When rice is dispatched or transferred, the system pops from the heap so the **earliest-expiring non-expired batch** is used first.
4. **`dict` (Fast Lookup by Shipment ID and Tracking Number):**
   - `shipments_by_id` and `shipments_by_tracking` allow instant O(1) lookup when searching a tracking code (`TRK...`) or shipment ID (`SHP-...`).
5. **Weighted Graph + Dijkstra + BFS:**
   - Warehouses and hubs are nodes; Indian highway corridors are weighted edges carrying **distance (km)**, **transit time (hours)**, and **freight cost (INR/ton)**.
   - **Dijkstra's algorithm** (`heapq`) finds the shortest, fastest, or cheapest route depending on the chosen metric.
   - **BFS** (`deque`) finds all hubs reachable from a warehouse within `k` hops.
6. **Stack (`list`) for Status History:**
   - Each shipment has a `StatusHistoryStack` backed by a Python `list`. Every valid status change pushes a new entry to the top (`append`), so the latest status is always at the top (`peek()`).
7. **Database Startup Rebuild:**
   - SQLite is the permanent source of truth. Whenever the app starts (`init_app_state()` -> `rebuild_core_registry()`), all in-memory queues, heaps, stacks, and lookup dictionaries are rebuilt cleanly from SQLite.

## 3. Stock, Capacity & Status Rules
- **No negative stock:** Dispatches and transfers check available non-expired stock first and raise `InsufficientStockError` if stock is too low.
- **No capacity overflow:** Receiving rice from a mill or transferring into another warehouse checks `current_stock_kg + quantity_kg <= capacity_kg` and raises `CapacityExceededError` if full.
- **Valid status transitions only:** `ALLOWED_TRANSITIONS` defines which next states are allowed (for example, `Placed` cannot jump straight to `Delivered`, and `Delivered` or `Cancelled` cannot change again). Invalid changes raise `InvalidStatusTransitionError`.

## 4. Regex Validation (`re.fullmatch`)
All inputs are checked across the full string with `re.fullmatch`:
- Shipment ID: `SHP-\d{4}-\d{6}` (example: `SHP-2026-000123`)
- Tracking Number: `TRK[A-Z0-9]{10}` (example: `TRK26IND00001`)
- Supplier ID: `SUP-\d{4}` (example: `SUP-1001`)
- Customer ID: `CUS-\d{4}` (example: `CUS-2001`)
- GSTIN: `\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]` (15-character Indian GST tax ID)
- Indian Mobile: `(\+91[- ]?)?[6-9]\d{9}` (10 digits starting 6–9, optional `+91`)
- PIN Code: `[1-9]\d{5}` (6-digit Indian postal code, never starts with 0)
- Email: `[\w.+-]+@[\w-]+(\.[\w-]+)+`

## 5. Analytics, Reports & Ethical Web Scraping
- **Pandas & NumPy:** Calculates average/median/95th-percentile delivery time, on-time delivery %, rice inflow/outflow/turnover ratio, order frequency (day/month/customer), and a **supplier score out of 100** combining on-time supply (50%), lead time speed (30%), and low rejection rate (20%).
- **Reports:** Warehouse, supplier, and delivery reports support date filtering, on-screen table preview, CSV download, and formatted Excel (`.xlsx`) download via `openpyxl`.
- **Web Data:** URLs live in `scraping/config.json`. Before fetching, the scraper checks `robots.txt` using `RobotFileParser`, enforces a per-host delay (rate limit), caches responses in `scraping/cache/web_cache.json`, and falls back to clearly labeled `OFFLINE SAMPLE DATA` if offline or disallowed.

## 6. Quick Viva Questions & Answers
- **Q: Why use FEFO instead of FIFO for rice?**
  *A: Two batches milled on different dates or stored differently can have different expiry dates. FEFO guarantees the oldest-expiring rice leaves the silo first to reduce spoilage.*
- **Q: How does your express queue keep ties fair?**
  *A: Every express item pushed to `heapq` includes an incrementing integer counter `(priority_rank, seq, shipment_id)`, so equal priorities are popped in exact arrival order.*
- **Q: Are the moving trucks on the home map real GPS feeds?**
  *A: No — they are clearly labeled as **SIMULATED LIVE TRANSIT** on the SVG map, moving along the Dijkstra-computed corridors between Indian warehouses and hubs.*
