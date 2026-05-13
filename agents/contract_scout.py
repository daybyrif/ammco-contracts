"""
Agent 1: Contract Scout
Fetches small business opportunities from SAM.gov and saves raw data.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

SAM_API_KEY = os.getenv("SAM_API_KEY", "")
DATA_DIR = Path("data")

NAICS_CODES = [
    "423420", "423620", "423990", "424120", "424210",
    "448190", "451110", "452319", "493110", "541614",
]

KEYWORDS = [
    "office supplies", "toner cartridges", "paper products", "pens pencils",
    "cleaning supplies", "janitorial supplies", "trash bags", "gloves",
    "safety vests", "first aid", "batteries", "flash drives", "keyboards mice",
    "printer paper", "hand sanitizer", "face masks", "uniforms",
    "storage bins", "labels", "envelopes",
]

# Only pull set-aside types compatible with AMMCO's SDB / Small Business certifications.
# This excludes full-and-open construction, defense, and large business contracts.
SETASIDE_CODES = [
    "SBA",      # Total Small Business Set-Aside
    "SDB",      # Small Disadvantaged Business
    "8A",       # 8(a) Program
    "8AN",      # 8(a) Sole Source
    "HZC",      # HUBZone
    "WOSB",     # Women-Owned Small Business
    "EDWOSB",   # Economically Disadvantaged WOSB
    "SDVOSBC",  # Service-Disabled Veteran-Owned Small Business
]

SAM_BASE_URL = "https://api.sam.gov/opportunities/v2/search"


def _date_str(dt: datetime) -> str:
    return dt.strftime("%m/%d/%Y")


def _build_params(posted_from: str, posted_to: str, keyword: str | None,
                  min_val: int, max_val: int, offset: int = 0) -> dict:
    params = {
        "api_key": SAM_API_KEY,
        "ptype": "o",
        "limit": 100,
        "offset": offset,
        "postedFrom": posted_from,
        "postedTo": posted_to,
        "active": "true",
        "typeOfSetAside": "SBA",  # Small Business set-asides only
    }
    if keyword:
        params["q"] = keyword
    return params


def _extract_opportunity(raw: dict) -> dict:
    """Normalise a SAM.gov opportunity record into our standard schema."""
    poc = raw.get("pointOfContact") or []
    poc_info = poc[0] if poc else {}

    place = raw.get("placeOfPerformance") or {}
    place_str = ", ".join(filter(None, [
        place.get("city", {}).get("name", ""),
        place.get("state", {}).get("code", ""),
    ])) or "Not specified"

    award = raw.get("award") or {}
    estimated_value = (
        raw.get("estimatedTotalValue")
        or award.get("amount")
        or raw.get("baseAndAllOptionsValue")
        or 0
    )
    try:
        estimated_value = float(str(estimated_value).replace(",", "").replace("$", ""))
    except (ValueError, TypeError):
        estimated_value = 0.0

    return {
        "title": raw.get("title", "Untitled"),
        "solicitationNumber": raw.get("solicitationNumber", ""),
        "agency": raw.get("fullParentPathName") or raw.get("organizationName") or raw.get("departmentName", "Unknown Agency"),
        "postedDate": raw.get("postedDate", ""),
        "responseDeadLine": raw.get("responseDeadLine", ""),
        "description": (raw.get("description") or "")[:2000],
        "placeOfPerformance": place_str,
        "pointOfContact": {
            "name": poc_info.get("fullName", ""),
            "email": poc_info.get("email", ""),
            "phone": poc_info.get("phone", ""),
        },
        "estimatedTotalValue": estimated_value,
        "typeOfSetAside": raw.get("typeOfSetAsideDescription") or raw.get("typeOfSetAside", ""),
        "contractType": raw.get("contractType", ""),
        "naicsCode": raw.get("naicsCode", ""),
        "sourceKeyword": raw.get("_source_keyword", ""),
    }


def _fetch_page(params: dict, retries: int = 3) -> dict | None:
    for attempt in range(retries):
        try:
            resp = requests.get(SAM_BASE_URL, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                wait = 2 ** attempt
                logger.warning("SAM.gov rate limited — waiting %ds", wait)
                time.sleep(wait)
            else:
                logger.warning("SAM.gov returned %d: %s", resp.status_code, resp.text[:200])
                return None
        except requests.RequestException as exc:
            logger.warning("SAM.gov request error (attempt %d): %s", attempt + 1, exc)
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None


_EXCLUDE_KEYWORDS = [
    "construction", "renovation", "remodel", "repair", "install", "installation",
    "architect", "engineering", "hvac", "roofing", "plumbing", "electrical work",
    "painting", "flooring", "concrete", "demolition", "grading", "paving",
    "aircraft", "missile", "ammunition", "weapon", "munition", "explosive",
    "software development", "it services", "consulting services", "staffing",
    "janitorial services", "grounds maintenance", "lawn", "mowing",
    "maintenance services", "inspection services", "audit", "study",
]


def _is_excluded(opp: dict) -> bool:
    """Return True if this contract is clearly not a simple product purchase."""
    text = (
        (opp.get("title") or "") + " " + (opp.get("description") or "")
    ).lower()
    return any(kw in text for kw in _EXCLUDE_KEYWORDS)


def fetch_opportunities(days_back: int = 3, min_value: int = 2000, max_value: int = 5000) -> list[dict]:
    """
    Pull opportunities from SAM.gov across all NAICS codes and keywords.
    Returns a deduplicated list of normalised opportunity dicts.
    """
    if not SAM_API_KEY:
        logger.error("SAM_API_KEY not set — cannot fetch opportunities")
        return []

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    today = datetime.utcnow()
    posted_from = _date_str(today - timedelta(days=days_back))
    posted_to = _date_str(today)

    seen_ids: set[str] = set()
    opportunities: list[dict] = []

    search_terms = [None] + KEYWORDS  # None = no keyword filter (NAICS only)

    for keyword in search_terms:
        label = keyword or "(NAICS only)"
        logger.info("Searching SAM.gov for: %s", label)

        offset = 0
        while True:
            params = _build_params(posted_from, posted_to, keyword, min_value, max_value, offset)
            data = _fetch_page(params)

            if not data:
                break

            records = data.get("opportunitiesData") or []
            total = data.get("totalRecords", 0)

            if not records:
                break

            for raw in records:
                sol_num = raw.get("solicitationNumber", "")
                uid = sol_num or raw.get("noticeId", "")
                if uid and uid in seen_ids:
                    continue
                if uid:
                    seen_ids.add(uid)

                # Value filter — only keep if within range or unknown
                try:
                    val = float(str(raw.get("estimatedTotalValue") or 0).replace(",", ""))
                except ValueError:
                    val = 0.0

                if val != 0.0 and not (min_value <= val <= max_value):
                    continue

                opp = _extract_opportunity(raw)
                opp["_source_keyword"] = keyword or ""

                # Drop contracts that are clearly construction, services, or defense
                if _is_excluded(opp):
                    continue

                opportunities.append(opp)

            logger.info("  %d/%d records fetched (offset %d)", len(opportunities), total, offset + len(records))

            offset += len(records)
            if offset >= min(total, 500):  # cap at 500 per term to avoid abuse
                break

            time.sleep(0.5)  # polite rate limiting

    logger.info("Contract scout complete: %d unique opportunities found", len(opportunities))
    return opportunities


def run(days_back: int = 3, min_value: int = 2000, max_value: int = 5000) -> list[dict]:
    opportunities = fetch_opportunities(days_back, min_value, max_value)

    out_path = DATA_DIR / "raw_opportunities.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(opportunities, f, indent=2, default=str)

    logger.info("Saved %d opportunities to %s", len(opportunities), out_path)
    return opportunities


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"Found {len(results)} opportunities")
