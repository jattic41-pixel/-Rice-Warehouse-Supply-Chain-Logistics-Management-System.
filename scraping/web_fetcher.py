"""Robots-aware, rate-limited, cached web data collector with clearly labeled offline samples."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import feedparser
import requests
from bs4 import BeautifulSoup

SCRAPING_DIR = Path(__file__).resolve().parent
CONFIG_PATH = SCRAPING_DIR / "config.json"
CACHE_PATH = SCRAPING_DIR / "cache" / "web_cache.json"

_LAST_REQUEST_BY_HOST: Dict[str, float] = {}

OFFLINE_SAMPLE_RICE_DETAILS: Dict[str, Any] = {
    "title": "Rice — Standard Food Grain Profile (OFFLINE SAMPLE DATA)",
    "summary": (
        "Rice (Oryza sativa) is India's primary staple cereal grain. Safe bulk warehousing recommends "
        "12–14% moisture content, cool dry storage near 15–20 °C, and 50–60% relative humidity to "
        "prevent spoilage and preserve milling quality."
    ),
    "facts": [
        {"label": "HSN Classification", "value": "1006 (Rice)"},
        {"label": "Standard Trade Unit", "value": "Kilogram (kg) / Quintal (100 kg) / Metric Ton (1000 kg)"},
        {"label": "Recommended Storage Temp", "value": "15 °C – 22 °C"},
        {"label": "Recommended Relative Humidity", "value": "50% – 60%"},
        {"label": "Dispatch Policy", "value": "FEFO (First-Expiry-First-Out)"},
    ],
    "source_url": "offline://sample/rice-product-reference",
    "source_label": "OFFLINE SAMPLE DATA (Fallback / Local Reference)",
    "is_offline_sample": True,
    "robots_allowed": True,
    "fetched_at": datetime.now(timezone.utc).isoformat(),
}

OFFLINE_SAMPLE_LOGISTICS_UPDATES: List[Dict[str, Any]] = [
    {
        "title": "[OFFLINE SAMPLE] NH-44 North-South Freight Corridor Operating Smoothly for Grain Trucks",
        "published": "2026-12-01",
        "summary": "Normal heavy commercial vehicle flow reported between Ludhiana, Karnal, Delhi NCR, and Hyderabad hubs.",
        "link": "offline://sample/nh44-update",
        "source_label": "OFFLINE SAMPLE DATA",
        "is_offline_sample": True,
    },
    {
        "title": "[OFFLINE SAMPLE] Dedicated Foodgrain Freight Rakes Prioritized for Eastern & Southern Corridors",
        "published": "2026-11-29",
        "summary": "FCI & regional grain logistics bulletin highlights steady rake availability from Raipur and Vijayawada.",
        "link": "offline://sample/rail-grain-update",
        "source_label": "OFFLINE SAMPLE DATA",
        "is_offline_sample": True,
    },
    {
        "title": "[OFFLINE SAMPLE] Coastal Monsoon Advisory: Tarpaulin & Moisture Checks on NH-16 Routes",
        "published": "2026-11-27",
        "summary": "Warehouses along Bardhaman–Kolkata–Vijayawada advised to log humidity before dispatch.",
        "link": "offline://sample/coastal-advisory",
        "source_label": "OFFLINE SAMPLE DATA",
        "is_offline_sample": True,
    },
    {
        "title": "[OFFLINE SAMPLE] GST e-Way Bill Compliance Reminder for Inter-State Rice Consignments",
        "published": "2026-11-24",
        "summary": "All rice dispatches above threshold require valid supplier/customer GSTIN and tracking documentation.",
        "link": "offline://sample/eway-bill-note",
        "source_label": "OFFLINE SAMPLE DATA",
        "is_offline_sample": True,
    },
]


def load_scraping_config(config_path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Load scraping URLs and rate-limit policy from config.json."""
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _rate_limit(url: str, min_interval: float) -> None:
    """Enforce per-host polite delay between HTTP requests."""
    host = urlparse(url).netloc
    now = time.monotonic()
    last = _LAST_REQUEST_BY_HOST.get(host)
    if last is not None:
        elapsed = now - last
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
    _LAST_REQUEST_BY_HOST[host] = time.monotonic()


def _check_robots_allowed(url: str, robots_url: str, user_agent: str, timeout: float) -> bool:
    """Fetch and evaluate robots.txt; return False if disallowed or unreachable."""
    try:
        resp = requests.get(robots_url, headers={"User-Agent": user_agent}, timeout=timeout)
        if resp.status_code >= 400:
            return False
        rp = RobotFileParser()
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(user_agent, url)
    except Exception:
        return False


def _read_cache(cache_path: Path = CACHE_PATH) -> Dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        with cache_path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _write_cache(payload: Dict[str, Any], cache_path: Path = CACHE_PATH) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)


def _fetch_rice_html(source: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch public rice product details using BeautifulSoup if robots.txt permits."""
    url = source["url"]
    robots_url = source["robots_url"]
    ua = cfg["user_agent"]
    timeout = float(cfg.get("request_timeout_seconds", 6))
    min_interval = float(cfg.get("min_request_interval_seconds", 2.0))

    if not _check_robots_allowed(url, robots_url, ua, timeout):
        return {
            **OFFLINE_SAMPLE_RICE_DETAILS,
            "status_note": f"Skipped live fetch ({url}): offline or robots.txt check failed; showing OFFLINE SAMPLE DATA.",
        }

    _rate_limit(url, min_interval)
    resp = requests.get(url, headers={"User-Agent": ua}, timeout=timeout)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else "Rice Reference"
    paragraphs = [
        p.get_text(" ", strip=True)
        for p in soup.select("div.mw-parser-output > p")
        if len(p.get_text(strip=True)) > 60
    ]
    summary = paragraphs[0][:420] + ("..." if len(paragraphs[0]) > 420 else "") if paragraphs else OFFLINE_SAMPLE_RICE_DETAILS["summary"]
    return {
        "title": f"{title} (LIVE PUBLIC SOURCE)",
        "summary": summary,
        "facts": OFFLINE_SAMPLE_RICE_DETAILS["facts"],
        "source_url": url,
        "source_label": f"LIVE PUBLIC SOURCE: {urlparse(url).netloc} (robots.txt permitted)",
        "is_offline_sample": False,
        "robots_allowed": True,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "status_note": "Fetched live with robots.txt permission.",
    }


def _fetch_logistics_rss(source: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch public logistics/transport RSS feed using feedparser if robots.txt permits."""
    url = source["url"]
    robots_url = source["robots_url"]
    ua = cfg["user_agent"]
    timeout = float(cfg.get("request_timeout_seconds", 6))
    min_interval = float(cfg.get("min_request_interval_seconds", 2.0))

    if not _check_robots_allowed(url, robots_url, ua, timeout):
        return {
            "items": OFFLINE_SAMPLE_LOGISTICS_UPDATES,
            "source_label": "OFFLINE SAMPLE DATA (Feed unreachable or robots.txt disallowed)",
            "is_offline_sample": True,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    _rate_limit(url, min_interval)
    resp = requests.get(url, headers={"User-Agent": ua}, timeout=timeout)
    resp.raise_for_status()
    parsed = feedparser.parse(resp.content)
    entries = []
    for entry in parsed.entries[:6]:
        entries.append(
            {
                "title": entry.get("title", "Logistics Bulletin"),
                "published": entry.get("published", "")[:16],
                "summary": BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)[:220],
                "link": entry.get("link", url),
                "source_label": f"LIVE RSS: {urlparse(url).netloc}",
                "is_offline_sample": False,
            }
        )
    if not entries:
        return {
            "items": OFFLINE_SAMPLE_LOGISTICS_UPDATES,
            "source_label": "OFFLINE SAMPLE DATA (Empty RSS response fallback)",
            "is_offline_sample": True,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
    return {
        "items": entries,
        "source_label": f"LIVE PUBLIC RSS: {urlparse(url).netloc} (robots.txt permitted)",
        "is_offline_sample": False,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }


def get_web_intel(force_refresh: bool = False, use_offline_only: bool = False) -> Dict[str, Any]:
    """Return cached or freshly fetched rice & logistics public updates, falling back cleanly to labeled offline samples."""
    cfg = load_scraping_config()
    ttl = float(cfg.get("cache_ttl_seconds", 3600))

    if use_offline_only:
        return {
            "rice_details": {
                **OFFLINE_SAMPLE_RICE_DETAILS,
                "status_note": "Showing labeled OFFLINE SAMPLE DATA (offline mode selected).",
            },
            "logistics_updates": OFFLINE_SAMPLE_LOGISTICS_UPDATES,
            "logistics_source_label": "OFFLINE SAMPLE DATA",
            "from_cache": False,
            "is_offline_sample": True,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    cached = _read_cache()
    if not force_refresh and cached:
        ts = cached.get("cached_epoch", 0)
        if time.time() - ts < ttl:
            return {**cached, "from_cache": True}

    sources = {s["id"]: s for s in cfg.get("sources", [])}
    try:
        rice_details = _fetch_rice_html(sources["rice_reference"], cfg)
    except Exception as exc:
        rice_details = {
            **OFFLINE_SAMPLE_RICE_DETAILS,
            "status_note": f"Live rice reference unavailable ({exc.__class__.__name__}); showing OFFLINE SAMPLE DATA.",
        }

    try:
        logistics = _fetch_logistics_rss(sources["india_food_transport_rss"], cfg)
    except Exception as exc:
        logistics = {
            "items": OFFLINE_SAMPLE_LOGISTICS_UPDATES,
            "source_label": f"OFFLINE SAMPLE DATA (Live RSS error: {exc.__class__.__name__})",
            "is_offline_sample": True,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    result = {
        "rice_details": rice_details,
        "logistics_updates": logistics["items"],
        "logistics_source_label": logistics["source_label"],
        "from_cache": False,
        "is_offline_sample": rice_details.get("is_offline_sample", True) and logistics.get("is_offline_sample", True),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "cached_epoch": time.time(),
    }
    _write_cache(result)
    return result
