"""
Agent 1: Contract Scout (Enhanced)
Searches SAM.gov for beginner-friendly federal contract opportunities.

Key improvements over baseline:
- Product-category synonyms expand search coverage across 25+ categories
- Filters to Contract Opportunities + Active only (skips awards, grants, etc.)
- Scores each opportunity 0-100 based on positive/negative signals
- Classifies as BID NOW / REVIEW MANUALLY / RESEARCH ONLY / SKIP
- Tracks status across runs via OpportunityTracker
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

from config.search_config import (
    PRODUCT_CATEGORIES,
    SCORING_POSITIVE,
    SCORING_NEGATIVE,
    CLASSIFICATION_THRESHOLDS,
    EXCLUDED_NOTICE_TYPES,
    HARD_EXCLUSION_KEYWORDS,
    MIN_CONTRACT_VALUE,
    MAX_CONTRACT_VALUE,
    DEFAULT_DAYS_BACK,
)
from agents.opportunity_tracker import OpportunityTracker

load_dotenv()

logger = logging.getLogger(__name__)

SAM_API_KEY = os.getenv("SAM_API_KEY", "")
DATA_DIR = Path("data")
SAM_BASE_URL = "https://api.sam.gov/opportunities/v2/search"


# ---------------------------------------------------------------------------
# Keyword expansion
# ---------------------------------------------------------------------------

def _build_search_terms() -> list[tuple[str, str, bool]]:
    """Return (search_term, category_key, easy_to_source) for every primary + synonym."""
    terms: list[tuple[str, str, bool]] = []
    for cat_key, cat in PRODUCT_CATEGORIES.items():
        easy = cat.get("easy_to_source", False)
        terms.append((cat["primary"], cat_key, easy))
        for syn in cat.get("synonyms", []):
            terms.append((syn, cat_key, easy))
    return terms


# ---------------------------------------------------------------------------
# SAM.gov API helpers
# ---------------------------------------------------------------------------

def _date_str(dt: datetime) -> str:
    return dt.strftime("%m/%d/%Y")


def _build_params(posted_from: str, posted_to: str, keyword: str, offset: int = 0) -> dict:
    return {
        "api_key": SAM_API_KEY,
        "ptype": "o",       # Contract Opportunities only (not awards, grants, etc.)
        "limit": 100,
        "offset": offset,
        "postedFrom": posted_from,
        "postedTo": posted_to,
        "active": "true",
        "q": keyword,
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
                logger.warning("SAM.gov %d: %s", resp.status_code, resp.text[:200])
                return None
        except requests.RequestException as exc:
            logger.warning("SAM.gov request error (attempt %d): %s", attempt + 1, exc)
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
    return None


# ---------------------------------------------------------------------------
# Record extraction
# ---------------------------------------------------------------------------

def _extract_opportunity(raw: dict, category: str, easy_to_source: bool) -> dict:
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

    notice_type = (
        raw.get("type")
        or raw.get("noticeType")
        or raw.get("baseType")
        or ""
    )

    # Build direct link to the opportunity
    notice_id = raw.get("noticeId", "")
    opportunity_url = f"https://sam.gov/opp/{notice_id}/view" if notice_id else ""
    links = raw.get("links") or []
    for link in links:
        if isinstance(link, dict) and link.get("rel") == "self":
            href = link.get("href", "")
            if href:
                opportunity_url = href
            break

    return {
        "title": raw.get("title", "Untitled"),
        "solicitationNumber": raw.get("solicitationNumber", ""),
        "noticeId": notice_id,
        "agency": (
            raw.get("fullParentPathName")
            or raw.get("organizationName")
            or raw.get("departmentName", "Unknown Agency")
        ),
        "noticeType": notice_type,
        "postedDate": raw.get("postedDate", ""),
        "responseDeadLine": raw.get("responseDeadLine", ""),
        "description": (raw.get("description") or "")[:3000],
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
        "opportunityUrl": opportunity_url,
        "_category": category,
        "_easy_to_source": easy_to_source,
    }


# ---------------------------------------------------------------------------
# Hard-exclusion filters
# ---------------------------------------------------------------------------

def _is_excluded_notice_type(opp: dict) -> bool:
    nt = (opp.get("noticeType") or "").lower()
    return any(excl.lower() in nt for excl in EXCLUDED_NOTICE_TYPES)


def _is_hard_excluded(opp: dict) -> bool:
    text = ((opp.get("title") or "") + " " + (opp.get("description") or "")).lower()
    return any(kw in text for kw in HARD_EXCLUSION_KEYWORDS)


def _value_in_range(raw: dict, min_val: int, max_val: int) -> bool:
    try:
        val = float(str(raw.get("estimatedTotalValue") or 0).replace(",", "").replace("$", ""))
    except (ValueError, TypeError):
        val = 0.0
    # val == 0 means unknown — keep it; otherwise must be in range
    return val == 0.0 or (min_val <= val <= max_val)


# ---------------------------------------------------------------------------
# Scoring engine
# ---------------------------------------------------------------------------

def _parse_deadline_days(deadline_str: str) -> int | None:
    """Return days until deadline, or None if unparseable."""
    if not deadline_str:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            dl = datetime.strptime(deadline_str[: len(fmt)], fmt).replace(tzinfo=timezone.utc)
            return (dl - datetime.now(timezone.utc)).days
        except ValueError:
            continue
    return None


def _score_opportunity(opp: dict) -> tuple[int, list[str], list[str]]:
    """
    Score an opportunity 0–100.
    Returns (score, positive_reasons, negative_reasons).
    """
    score = 0
    pos: list[str] = []
    neg: list[str] = []

    title = (opp.get("title") or "").lower()
    desc = (opp.get("description") or "").lower()
    text = title + " " + desc
    notice_type = (opp.get("noticeType") or "").lower()
    setaside = (opp.get("typeOfSetAside") or "").lower()

    # ---- Positive: notice type ----
    combined_syns = ["combined synopsis", "combined synopsis/solicitation"]
    rfq_syns = ["solicitation", "request for quotation", "rfq"]

    if any(s in notice_type for s in combined_syns) or any(s in title for s in combined_syns):
        w = SCORING_POSITIVE["combined_synopsis"]
        score += w
        pos.append(f"Combined Synopsis/Solicitation (+{w})")
    elif any(s in notice_type for s in rfq_syns) or any(s in title for s in rfq_syns):
        w = SCORING_POSITIVE["rfq_or_solicitation"]
        score += w
        pos.append(f"RFQ or Solicitation (+{w})")

    # ---- Positive: set-aside ----
    sb_keywords = ["small business", "sba", "sdvosb", "wosb", "hubzone", "8(a)", "sdb"]
    if any(k in setaside for k in sb_keywords):
        w = SCORING_POSITIVE["small_business_setaside"]
        score += w
        pos.append(f"Small Business Set-Aside (+{w})")

    # ---- Positive: commercial/brand-name indicators ----
    if "brand name" in text:
        w = SCORING_POSITIVE["brand_name_or_equal"]
        score += w
        pos.append(f"Brand Name or Equal (+{w})")

    if "commercial item" in text or "commercial product" in text or "far 12" in text or "far part 12" in text:
        w = SCORING_POSITIVE["commercial_item"]
        score += w
        pos.append(f"Commercial Item (FAR Part 12) (+{w})")

    # ---- Positive: deadline urgency ----
    days_until = _parse_deadline_days(opp.get("responseDeadLine", ""))
    if days_until is not None:
        if days_until < 0:
            w = SCORING_NEGATIVE["deadline_expired_or_imminent"]
            score += w
            neg.append(f"Deadline already passed ({w})")
        elif days_until <= 2:
            w = SCORING_NEGATIVE["deadline_expired_or_imminent"]
            score += w
            neg.append(f"Only {days_until} day(s) left — too tight ({w})")
        elif days_until <= 14:
            w = SCORING_POSITIVE["deadline_within_14_days"]
            score += w
            pos.append(f"Deadline in {days_until} days (+{w})")

    # ---- Positive: easy to source ----
    if opp.get("_easy_to_source"):
        w = SCORING_POSITIVE["easy_to_source_product"]
        score += w
        pos.append(f"Easy-to-source product category (+{w})")

    # ---- Positive: quantity/location clarity ----
    qty_signals = [" qty", "quantity", " each", " units", " boxes", " cases", " pairs", "delivery location", "deliver to"]
    if any(q in text for q in qty_signals):
        w = SCORING_POSITIVE["clear_quantity_location"]
        score += w
        pos.append(f"Quantity and delivery location specified (+{w})")

    # ---- Positive: low shipping complexity ----
    light_item_signals = ["cable", "gloves", "sanitizer", "oximeter", "resistance band", "keyboard", "mouse", "webcam", "pulse ox"]
    if any(s in text for s in light_item_signals):
        w = SCORING_POSITIVE["low_shipping_complexity"]
        score += w
        pos.append(f"Light/small item — low shipping complexity (+{w})")

    # ---- Negative signals ----
    if "pdm" in text or "product demonstration model" in text:
        w = SCORING_NEGATIVE["pdm_required"]
        score += w
        neg.append(f"PDM (Product Demonstration Model) required ({w})")

    if "technical proposal" in text or "technical approach" in text or "technical volume" in text:
        w = SCORING_NEGATIVE["technical_proposal_required"]
        score += w
        neg.append(f"Technical proposal required ({w})")

    if "berry amendment" in text or "10 usc 2533" in text:
        w = SCORING_NEGATIVE["berry_amendment"]
        score += w
        neg.append(f"Berry Amendment — domestic manufacturing required ({w})")

    if any(m in text for m in ["must be manufactured", "manufacture to spec", "custom fabrication", "fabricate to"]):
        w = SCORING_NEGATIVE["manufacturing_required"]
        score += w
        neg.append(f"Manufacturing/fabrication required ({w})")

    if "idiq" in text or "indefinite delivery" in text or "multiple award" in text or "multi-year" in text:
        w = SCORING_NEGATIVE["idiq_multi_year"]
        score += w
        neg.append(f"IDIQ or multi-year contract structure ({w})")

    if "past performance" in text and any(w in text for w in ["heavily weighted", "significant weight", "primary factor"]):
        w = SCORING_NEGATIVE["past_performance_heavily_weighted"]
        score += w
        neg.append(f"Past performance heavily weighted ({w})")

    if any(t in text for t in ["test report", "test certification", "laboratory test", "testing data"]):
        w = SCORING_NEGATIVE["testing_report_required"]
        score += w
        neg.append(f"Testing report/certification required ({w})")

    if any(m in text for m in ["fda approved", "fda cleared", "pharmaceutical grade", "drug product", "clinical trial"]):
        w = SCORING_NEGATIVE["complex_medical_pharma"]
        score += w
        neg.append(f"Complex medical/pharmaceutical compliance ({w})")

    if any(c in text for c in ["construction contract", "staffing services", "janitorial service", "grounds maintenance"]):
        w = SCORING_NEGATIVE["construction_service_staffing"]
        score += w
        neg.append(f"Construction/staffing/services scope ({w})")

    score = max(0, min(100, score))
    return score, pos, neg


def _classify(score: int, notice_type: str) -> str:
    if "sources sought" in notice_type.lower():
        return "RESEARCH ONLY"
    if score >= CLASSIFICATION_THRESHOLDS["BID NOW"]:
        return "BID NOW"
    if score >= CLASSIFICATION_THRESHOLDS["REVIEW MANUALLY"]:
        return "REVIEW MANUALLY"
    if score >= CLASSIFICATION_THRESHOLDS["RESEARCH ONLY"]:
        return "RESEARCH ONLY"
    return "SKIP"


def _skip_reason(opp: dict) -> str:
    """Return a human-readable reason why an opportunity was classified as SKIP."""
    neg = opp.get("score_negative_reasons", [])
    if neg:
        return "; ".join(neg[:2])
    score = opp.get("opportunity_score", 0)
    return f"Score too low ({score}/100) — no strong beginner-friendly signals"


# ---------------------------------------------------------------------------
# Main fetch function
# ---------------------------------------------------------------------------

def fetch_opportunities(
    days_back: int = DEFAULT_DAYS_BACK,
    min_value: int = MIN_CONTRACT_VALUE,
    max_value: int = MAX_CONTRACT_VALUE,
) -> list[dict]:
    if not SAM_API_KEY:
        logger.error("SAM_API_KEY not set — cannot fetch from SAM.gov")
        return []

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tracker = OpportunityTracker()

    today = datetime.now(timezone.utc)
    posted_from = _date_str(today - timedelta(days=days_back))
    posted_to = _date_str(today)

    search_terms = _build_search_terms()
    logger.info(
        "Contract Scout: %d search terms across %d product categories",
        len(search_terms), len(PRODUCT_CATEGORIES),
    )
    logger.info("Date range: %s → %s | Value range: $%s–$%s", posted_from, posted_to, min_value, max_value)

    seen_ids: set[str] = set()
    opportunities: list[dict] = []
    hard_excluded = 0

    for keyword, category, easy_to_source in search_terms:
        logger.info("  Searching: '%s' (category: %s)", keyword, category)
        offset = 0

        while True:
            params = _build_params(posted_from, posted_to, keyword, offset)
            data = _fetch_page(params)
            if not data:
                break

            records = data.get("opportunitiesData") or []
            total = data.get("totalRecords", 0)
            if not records:
                break

            for raw in records:
                sol_num = raw.get("solicitationNumber", "")
                notice_id = raw.get("noticeId", "")
                uid = sol_num or notice_id

                if uid and uid in seen_ids:
                    continue
                if uid:
                    seen_ids.add(uid)

                if not _value_in_range(raw, min_value, max_value):
                    continue

                opp = _extract_opportunity(raw, category, easy_to_source)

                if _is_excluded_notice_type(opp) or _is_hard_excluded(opp):
                    hard_excluded += 1
                    continue

                score, pos_reasons, neg_reasons = _score_opportunity(opp)
                classification = _classify(score, opp.get("noticeType", ""))

                opp["opportunity_score"] = score
                opp["score_positive_reasons"] = pos_reasons
                opp["score_negative_reasons"] = neg_reasons
                opp["classification"] = classification
                opp["skip_reason"] = _skip_reason(opp) if classification == "SKIP" else ""

                # Tracker: preserve human-set status; mark new on first sighting
                existing_status = tracker.get_status(uid)
                opp["tracker_status"] = existing_status or "new"
                opp["is_new"] = existing_status is None
                tracker.mark_seen(uid, opp)

                opportunities.append(opp)

            logger.debug("  offset %d / %d total", offset + len(records), total)
            offset += len(records)
            if offset >= min(total, 500):
                break
            time.sleep(0.5)

    tracker.save()

    # Sort: BID NOW → REVIEW → RESEARCH → SKIP; within group, by score descending
    order = {"BID NOW": 0, "REVIEW MANUALLY": 1, "RESEARCH ONLY": 2, "SKIP": 3}
    opportunities.sort(key=lambda o: (order.get(o["classification"], 4), -o["opportunity_score"]))

    bid_now  = sum(1 for o in opportunities if o["classification"] == "BID NOW")
    review   = sum(1 for o in opportunities if o["classification"] == "REVIEW MANUALLY")
    research = sum(1 for o in opportunities if o["classification"] == "RESEARCH ONLY")
    skip     = sum(1 for o in opportunities if o["classification"] == "SKIP")

    logger.info(
        "Scout done: %d total | BID NOW: %d | REVIEW: %d | RESEARCH: %d | SKIP: %d | Hard-excluded: %d",
        len(opportunities), bid_now, review, research, skip, hard_excluded,
    )
    tracker_summary = tracker.summary()
    logger.info("Tracker: %s", tracker_summary)

    return opportunities


def run(
    days_back: int = DEFAULT_DAYS_BACK,
    min_value: int = MIN_CONTRACT_VALUE,
    max_value: int = MAX_CONTRACT_VALUE,
) -> list[dict]:
    opportunities = fetch_opportunities(days_back, min_value, max_value)

    out_path = DATA_DIR / "raw_opportunities.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(opportunities, f, indent=2, default=str)

    logger.info("Saved %d opportunities → %s", len(opportunities), out_path)
    return opportunities


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"\nFound {len(results)} opportunities")
    for opp in results[:10]:
        new_tag = " [NEW]" if opp.get("is_new") else ""
        print(
            f"  [{opp['classification']:20s}] score={opp['opportunity_score']:3d}"
            f"  {opp['title'][:55]}{new_tag}"
        )
