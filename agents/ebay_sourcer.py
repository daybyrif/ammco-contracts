"""
Agent 3: eBay Sourcer
Searches eBay for each opportunity's items and calculates sourcing costs.
Falls back to Amazon/Google Shopping URLs if eBay is blocked.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.parse
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

EBAY_APP_ID = os.getenv("EBAY_APP_ID", "PENDING")
DATA_DIR = Path("data")

EBAY_FINDING_API = "https://svcs.ebay.com/services/search/FindingService/v1"
EBAY_SEARCH_URL = "https://www.ebay.com/sch/i.html"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


# ---------------------------------------------------------------------------
# eBay Finding API (when EBAY_APP_ID is configured)
# ---------------------------------------------------------------------------

def _search_ebay_api(search_term: str, max_results: int = 5) -> list[dict]:
    params = {
        "OPERATION-NAME": "findItemsByKeywords",
        "SERVICE-VERSION": "1.0.0",
        "SECURITY-APPNAME": EBAY_APP_ID,
        "RESPONSE-DATA-FORMAT": "JSON",
        "REST-PAYLOAD": "",
        "keywords": search_term,
        "paginationInput.entriesPerPage": max_results,
        "sortOrder": "PricePlusShippingLowest",
        "itemFilter(0).name": "ListingType",
        "itemFilter(0).value": "FixedPrice",
    }

    try:
        resp = requests.get(EBAY_FINDING_API, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()

        search_result = (
            data.get("findItemsByKeywordsResponse", [{}])[0]
            .get("searchResult", [{}])[0]
        )
        items = search_result.get("item", [])

        results = []
        for item in items[:3]:
            price_info = item.get("sellingStatus", [{}])[0].get("currentPrice", [{}])[0]
            ship_info = item.get("shippingInfo", [{}])[0]
            ship_cost_list = ship_info.get("shippingServiceCost", [{}])
            ship_cost = float(ship_cost_list[0].get("__value__", 0)) if ship_cost_list else 0.0

            results.append({
                "title": item.get("title", [{}])[0].get("__value__", ""),
                "price": float(price_info.get("__value__", 0)),
                "seller_rating": "",
                "quantity_available": 1,
                "shipping_cost": ship_cost,
                "seller_location": item.get("country", [{}])[0] if isinstance(item.get("country"), list) else "",
                "url": item.get("viewItemURL", [{}])[0].get("__value__", ""),
            })

        return results

    except Exception as exc:
        logger.warning("eBay API error for '%s': %s", search_term, exc)
        return []


# ---------------------------------------------------------------------------
# eBay web scraping fallback
# ---------------------------------------------------------------------------

def _parse_price(text: str) -> float:
    match = re.search(r"[\d,]+\.?\d*", text.replace(",", ""))
    try:
        return float(match.group()) if match else 0.0
    except (ValueError, AttributeError):
        return 0.0


def _search_ebay_scrape(search_term: str) -> list[dict]:
    url = EBAY_SEARCH_URL
    params = {"_nkw": search_term, "_sop": "15", "LH_BIN": "1"}
    full_url = f"{url}?{urllib.parse.urlencode(params)}"

    try:
        resp = requests.get(full_url, headers=HEADERS, timeout=20)
        if resp.status_code != 200:
            logger.warning("eBay scrape returned %d for '%s'", resp.status_code, search_term)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        listings = soup.select("li.s-item")[:6]

        results = []
        for listing in listings:
            title_tag = listing.select_one(".s-item__title")
            price_tag = listing.select_one(".s-item__price")
            ship_tag = listing.select_one(".s-item__shipping, .s-item__freeXDays")
            link_tag = listing.select_one("a.s-item__link")
            seller_tag = listing.select_one(".s-item__seller-info-text")
            loc_tag = listing.select_one(".s-item__location")

            if not title_tag or not price_tag or not link_tag:
                continue

            title = title_tag.get_text(strip=True)
            if title.lower() in ("shop on ebay", ""):
                continue

            price_text = price_tag.get_text(strip=True)
            # Handle price ranges — take the lower bound
            price_match = re.search(r"\$?([\d,]+\.?\d*)", price_text.replace(",", ""))
            price = float(price_match.group(1)) if price_match else 0.0

            ship_text = (ship_tag.get_text(strip=True) if ship_tag else "")
            if "free" in ship_text.lower():
                ship_cost = 0.0
            else:
                ship_cost = _parse_price(ship_text)

            seller_rating = ""
            if seller_tag:
                rating_match = re.search(r"([\d.]+)%", seller_tag.get_text())
                seller_rating = f"{rating_match.group(1)}%" if rating_match else ""

            results.append({
                "title": title,
                "price": price,
                "seller_rating": seller_rating,
                "quantity_available": 1,
                "shipping_cost": ship_cost,
                "seller_location": loc_tag.get_text(strip=True) if loc_tag else "Unknown",
                "url": link_tag.get("href", ""),
            })

            if len(results) >= 3:
                break

        return results

    except Exception as exc:
        logger.warning("eBay scraping error for '%s': %s", search_term, exc)
        return []


# ---------------------------------------------------------------------------
# Fallback: manual search URLs
# ---------------------------------------------------------------------------

def _fallback_urls(search_term: str) -> dict:
    encoded = urllib.parse.quote_plus(search_term)
    return {
        "ebay_url": f"https://www.ebay.com/sch/i.html?_nkw={encoded}&_sop=15&LH_BIN=1",
        "amazon_url": f"https://www.amazon.com/s?k={encoded}",
        "google_shopping_url": f"https://www.google.com/search?tbm=shop&q={encoded}",
    }


# ---------------------------------------------------------------------------
# Sourcing logic per opportunity
# ---------------------------------------------------------------------------

def _source_opportunity(opp: dict) -> dict:
    search_terms: list[str] = opp.get("ebay_search_terms") or [opp.get("title", "supplies")]

    all_listings: list[dict] = []
    use_api = EBAY_APP_ID and EBAY_APP_ID.upper() != "PENDING"

    for term in search_terms[:3]:
        if use_api:
            listings = _search_ebay_api(term)
        else:
            listings = _search_ebay_scrape(term)

        if listings:
            all_listings.extend(listings)
        else:
            logger.info("  No eBay results for '%s' — will provide fallback URLs", term)

        time.sleep(1.0)  # respectful pause

    # Deduplicate by URL, keep top 3 by total cost
    seen_urls: set[str] = set()
    unique: list[dict] = []
    for listing in all_listings:
        url = listing.get("url", "")
        if url not in seen_urls:
            seen_urls.add(url)
            listing["total_cost"] = listing["price"] + listing.get("shipping_cost", 0)
            unique.append(listing)

    unique.sort(key=lambda x: x["total_cost"])
    top_3 = unique[:3]

    # Build fallback URLs regardless
    primary_term = search_terms[0] if search_terms else opp.get("title", "")
    fallback = _fallback_urls(primary_term)

    if not top_3:
        logger.warning("  No eBay listings found — providing manual search URLs")
        source_data = {
            "ebay_results": [],
            "lowest_source_cost": 0.0,
            "highest_source_cost": 0.0,
            "recommended_source": None,
            "estimated_profit": 0.0,
            "roi_percentage": 0.0,
            "fulfillment_risk": "High",
            "sourcing_method": "manual_lookup_required",
            **fallback,
        }
    else:
        lowest = top_3[0]["total_cost"]
        highest = top_3[-1]["total_cost"]
        recommended = top_3[0]

        bid_price = float(opp.get("recommended_bid_price") or opp.get("estimatedTotalValue") or 0)
        estimated_profit = bid_price - lowest if bid_price > 0 else 0.0
        roi = (estimated_profit / lowest * 100) if lowest > 0 else 0.0

        # Fulfillment risk based on seller location and rating
        risk = "Low"
        if recommended.get("seller_location", "").lower() not in ("us", "united states", ""):
            risk = "Medium"
        if lowest == 0 or bid_price == 0:
            risk = "High"

        source_data = {
            "ebay_results": top_3,
            "lowest_source_cost": round(lowest, 2),
            "highest_source_cost": round(highest, 2),
            "recommended_source": recommended,
            "estimated_profit": round(estimated_profit, 2),
            "roi_percentage": round(roi, 1),
            "fulfillment_risk": risk,
            "sourcing_method": "ebay_api" if use_api else "ebay_scrape",
            **fallback,
        }

    return {**opp, **source_data}


def source_opportunities(opportunities: list[dict]) -> list[dict]:
    sourced: list[dict] = []

    for i, opp in enumerate(opportunities):
        logger.info("Sourcing %d/%d: %s", i + 1, len(opportunities), opp.get("title", "")[:60])
        try:
            result = _source_opportunity(opp)
            sourced.append(result)
        except Exception as exc:
            logger.error("Error sourcing %s: %s", opp.get("solicitationNumber", ""), exc)
            sourced.append({**opp, "ebay_results": [], "fulfillment_risk": "High",
                            "sourcing_method": "error", "lowest_source_cost": 0.0,
                            "highest_source_cost": 0.0, "estimated_profit": 0.0, "roi_percentage": 0.0})

    return sourced


def run(opportunities: list[dict] | None = None) -> list[dict]:
    if opportunities is None:
        path = DATA_DIR / "analyzed_opportunities.json"
        if not path.exists():
            logger.error("No analyzed_opportunities.json found")
            return []
        with open(path, encoding="utf-8") as f:
            opportunities = json.load(f)

    logger.info("Starting eBay sourcing for %d opportunities", len(opportunities))
    sourced = source_opportunities(opportunities)

    out_path = DATA_DIR / "sourced_opportunities.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(sourced, f, indent=2, default=str)

    logger.info("eBay sourcer complete: %d records saved to %s", len(sourced), out_path)
    return sourced


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"Sourced: {len(results)} opportunities")
