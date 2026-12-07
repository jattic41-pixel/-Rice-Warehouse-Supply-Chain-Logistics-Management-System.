"""NiceGUI user simulation smoke tests across all RiceRoute views and dock navigation."""

import pytest
from nicegui.testing import user_simulation

from core import core_registry
from models import configure_database
from models.database import DEFAULT_DB_PATH
from seed import seed_database
from ui.app import index_page


@pytest.fixture()
def seeded_ui_db(tmp_path):
    db_file = tmp_path / "ui_test.db"
    configure_database(f"sqlite:///{db_file}")
    seed_database(reset=False, db_path=db_file)
    yield db_file
    configure_database(f"sqlite:///{DEFAULT_DB_PATH}")
    core_registry.clear_runtime_indexes()


@pytest.fixture()
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_ui_all_views_and_search(seeded_ui_db):
    async with user_simulation(index_page) as user:
        await user.open("/")
        await user.should_see("National Rice Silo & Simulated Transit Canvas")
        await user.should_see("Route & Reachability Explorer")
        await user.should_see("SIMULATED LIVE TRANSIT")

        # Navigate via floating bottom dock buttons
        user.find("Order Queue").click()
        await user.should_see("Rice Order Queue & Dispatch Conveyor")
        await user.should_see("Express Priority Lane")
        await user.should_see("Normal Rice Sack Conveyor Belt")

        # Click Process Next Queued Order button
        user.find("Process Next Queued Order (FEFO Pick)").click()
        await user.should_see("Orders & Status Lifecycle Workbench")

        # Tracking view
        user.find("Tracking").click()
        await user.should_see("Rice Delivery Tracking")
        await user.should_see("RICEROUTE INDIA FREIGHT PASS")

        # Inventory view
        user.find("Inventory").click()
        await user.should_see("Rice Warehouses, FEFO Batches & Ledger")
        await user.should_see("Product Master: Rice (kg)")
        user.find("Stock Movement Ledger").click()
        await user.should_see("Receive Rice (Inbound)")
        user.find("Receive Rice (Inbound)").click()
        await user.should_see("Receive Inbound Rice from Supplier Mill")
        user.find("Cancel").click()

        # Partners view
        user.find("Partners").click()
        await user.should_see("Rice Mill Suppliers & Indian Customers")
        user.find("Customers (India Buyers)").click()
        await user.should_see("Wholesaler")

        # Analytics & Reports view
        user.find("Analytics & Reports").click()
        await user.should_see("ANALYTICS & LOGISTICS INTELLIGENCE")
        await user.should_see("Date-Filtered Reports & Downloads")
        await user.should_see("Public Web Data: Rice Grain & India Logistics Bulletins")

        # Open Ctrl+K Search Palette via header button
        user.find("Search (Ctrl+K)").click()
        await user.should_see("Quick Search & Jump (Ctrl + K)")
