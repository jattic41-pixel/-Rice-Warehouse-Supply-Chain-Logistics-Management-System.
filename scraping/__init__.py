"""Web data scraping package for RiceRoute."""

from scraping.web_fetcher import (
    OFFLINE_SAMPLE_LOGISTICS_UPDATES,
    OFFLINE_SAMPLE_RICE_DETAILS,
    get_web_intel,
    load_scraping_config,
)

__all__ = [
    "OFFLINE_SAMPLE_LOGISTICS_UPDATES",
    "OFFLINE_SAMPLE_RICE_DETAILS",
    "get_web_intel",
    "load_scraping_config",
]
