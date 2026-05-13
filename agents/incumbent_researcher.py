"""
Agent 9: Incumbent Researcher
Researches who currently holds similar contracts using USASpending.gov API (no key needed).
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

import anthropic
import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
DATA_DIR = Path("data")
MODEL = "claude-sonnet-4-6"

USASPENDING_URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"

AMMCO_NAICS = [
    "423420", "423620", "423990", "424120", "424210",
    "448190", "451110", "452319", "493110", "518210",
    "541511", "541512", "541613", "541614", "541810",
]

AWARD_FIELDS = [
    "Award ID",
    "Recipient Name",
    "Award Amount",
    "Awarding Agency",
    "Award Date",
    "Description",
    "Period of Performance Current End Date",
    "NAICS Code",
]


# ---------------------------------------------------------------------------
# USASpending.gov API helpers
# ---------------------------------------------------------------------------

def search_usaspending(keywords: list[str], naics: str | None = None) -> list[dict]:
    """Search USASpending.gov for past contract awards matching keywords.

    Returns up to 10 results sorted by Award Amount descending, covering the last 3 years.
    """
    three_years_ago = (datetime.utcnow() - timedelta(days=3 * 365)).strftime("%Y-%m-%d")
    today = datetime.utcnow().strftime("%Y-%m-%d")

    filters: dict = {
        "time_period": [{"start_date": three_years_ago, "end_date": today}],
        "award_type_codes": ["A", "B", "C", "D"],
        "keywords": keywords,
    }
    if naics:
        filters["naics_codes"] = [naics]

    payload = {
        "filters": filters,
        "fields": AWARD_FIELDS,
        "sort": "Award Amount",
        "order": "desc",
        "limit": 10,
        "page": 1,
    }

    try:
        resp = requests.post(
            USASPENDING_URL,
            json=payload,
            timeout=20,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        logger.debug("USASpending: %d results for keywords=%s", len(results), keywords)
        return results
    except Exception as exc:
        logger.warning("USASpending API error (keywords=%s): %s", keywords, exc)
        return []


def get_expiring_contracts(naics_codes: list[str] | None = None) -> list[dict]:
    """Find contracts expiring in the next 180 days across AMMCO's NAICS codes.

    These are active recompete opportunities AMMCO can target before they expire.
    """
    if naics_codes is None:
        naics_codes = AMMCO_NAICS

    three_years_ago = (datetime.utcnow() - timedelta(days=3 * 365)).strftime("%Y-%m-%d")
    today = datetime.utcnow().strftime("%Y-%m-%d")
    cutoff = datetime.utcnow() + timedelta(days=180)

    expiring: list[dict] = []

    for naics in naics_codes:
        payload = {
            "filters": {
                "time_period": [{"start_date": three_years_ago, "end_date": today}],
                "award_type_codes": ["A", "B", "C", "D"],
                "naics_codes": [naics],
            },
            "fields": AWARD_FIELDS,
            "sort": "Award Amount",
            "order": "desc",
            "limit": 10,
            "page": 1,
        }

        try:
            resp = requests.post(
                USASPENDING_URL,
                json=payload,
                timeout=20,
                headers={"Content-Type": "application/json"},
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])

            for award in results:
                end_str = award.get("Period of Performance Current End Date")
                if not end_str:
                    continue
                try:
                    end_date = datetime.strptime(end_str[:10], "%Y-%m-%d")
                    if datetime.utcnow() <= end_date <= cutoff:
                        award["_naics_searched"] = naics
                        expiring.append(award)
                except ValueError:
                    continue

        except Exception as exc:
            logger.warning("USASpending expiring contracts error (NAICS %s): %s", naics, exc)

    # Deduplicate by Award ID
    seen: set[str] = set()
    unique: list[dict] = []
    for award in expiring:
        aid = award.get("Award ID", "")
        if aid and aid not in seen:
            seen.add(aid)
            unique.append(award)

    logger.info("Found %d expiring contracts across %d NAICS codes", len(unique), len(naics_codes))
    return unique


# ---------------------------------------------------------------------------
# Claude-powered incumbent analysis
# ---------------------------------------------------------------------------

def analyze_incumbent(opportunity: dict, past_awards: list[dict]) -> dict:
    """Use Claude to produce competitive intelligence from past award data."""
    if not past_awards:
        return {
            "incumbent": "Unknown",
            "incumbent_price": "Unknown",
            "competition_level": "Medium",
            "incumbent_weakness": "No past award data found — may be a new requirement or niche buy.",
            "win_strategy": (
                "Position AMMCO as the low-cost SDB-certified alternative. "
                "Emphasize rapid delivery and NY warehouse for quick fulfillment. "
                "Highlight certifications to appeal to set-aside requirements."
            ),
            "price_to_beat": None,
            "recompete_risk": "Medium",
            "our_advantage": (
                "SDB certification provides set-aside advantage; no entrenched incumbent identified."
            ),
        }

    if not ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — returning default incumbent analysis")
        return _default_incumbent_analysis(opportunity, past_awards)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    awards_summary = json.dumps(past_awards[:5], indent=2, default=str)[:2000]
    opp_text = (
        f"Title: {opportunity.get('title', '')}\n"
        f"Agency: {opportunity.get('agency', '')}\n"
        f"NAICS: {opportunity.get('naicsCode', '')}\n"
        f"Estimated Value: ${float(opportunity.get('estimatedTotalValue') or 0):,.2f}\n"
        f"Description: {str(opportunity.get('description', ''))[:400]}"
    )

    prompt = (
        "You are a government contracting intelligence analyst for AMMCO LLC, "
        "a Small Disadvantaged Business (SDB) reseller in New York.\n\n"
        f"New Opportunity:\n{opp_text}\n\n"
        f"Past Awards Found (similar contracts):\n{awards_summary}\n\n"
        "Analyze the competitive landscape and return a JSON object with these exact fields:\n"
        "- incumbent (string): Name of the most likely incumbent contractor, or 'Unknown'\n"
        "- incumbent_price (string): Their likely contract value, e.g. '$45,000' or 'Unknown'\n"
        "- competition_level (string): 'Low', 'Medium', or 'High'\n"
        "- incumbent_weakness (string): One sentence on their main vulnerability\n"
        "- win_strategy (string): 2-3 sentences on how AMMCO LLC can win this contract\n"
        "- price_to_beat (float or null): Dollar amount AMMCO should aim to beat, or null\n"
        "- recompete_risk (string): 'Low', 'Medium', or 'High' — risk the incumbent defends strongly\n"
        "- our_advantage (string): One sentence on AMMCO's specific advantage for this contract\n\n"
        "Return valid JSON only. No markdown, no explanation."
    )

    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[a-z]*\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
        return json.loads(raw)
    except Exception as exc:
        logger.error("Claude API error in incumbent analysis: %s", exc)
        return _default_incumbent_analysis(opportunity, past_awards)


def _default_incumbent_analysis(opportunity: dict, past_awards: list[dict]) -> dict:
    top = past_awards[0] if past_awards else {}
    incumbent = top.get("Recipient Name", "Unknown")
    amount = top.get("Award Amount")
    price_str = f"${float(amount):,.0f}" if amount else "Unknown"

    return {
        "incumbent": incumbent,
        "incumbent_price": price_str,
        "competition_level": "Medium",
        "incumbent_weakness": "Unable to determine without AI analysis — review past awards manually.",
        "win_strategy": (
            "Offer competitive pricing as an SDB-certified small business. "
            "Emphasize AMMCO's in-house NY warehouse for rapid delivery. "
            "Highlight international sourcing for cost advantages."
        ),
        "price_to_beat": round(float(amount) * 0.95, 2) if amount else None,
        "recompete_risk": "Medium",
        "our_advantage": (
            "SDB certification and competitive sourcing network provide cost and compliance advantages."
        ),
    }


# ---------------------------------------------------------------------------
# Keyword extraction
# ---------------------------------------------------------------------------

def _extract_keywords(opportunity: dict) -> list[str]:
    """Extract meaningful search keywords from an opportunity title and items."""
    title = opportunity.get("title", "")
    items = opportunity.get("items_needed", [])
    item_names = [i.get("name", "") for i in items if isinstance(i, dict)]

    raw_words = (title + " " + " ".join(item_names)).split()
    stopwords = {
        "the", "and", "for", "of", "to", "a", "an", "in", "at", "by", "with",
        "from", "or", "supply", "supplies", "delivery", "various", "items", "multiple",
        "government", "federal", "contract", "purchase",
    }
    keywords = [
        w.strip(".,;:()") for w in raw_words
        if len(w) > 3 and w.lower().strip(".,;:()") not in stopwords
    ]

    seen: set[str] = set()
    unique: list[str] = []
    for kw in keywords:
        lk = kw.lower()
        if lk not in seen:
            seen.add(lk)
            unique.append(kw)

    return unique[:5] if unique else [title[:30]]


# ---------------------------------------------------------------------------
# Pipeline entry point
# ---------------------------------------------------------------------------

def run_incumbent_research() -> None:
    """Enrich all opportunities with incumbent intelligence and save results."""
    input_path = DATA_DIR / "final_opportunities.json"
    if not input_path.exists():
        logger.error("final_opportunities.json not found — skipping incumbent research")
        return

    with open(input_path, encoding="utf-8") as f:
        opportunities = json.load(f)

    logger.info("Running incumbent research for %d opportunities", len(opportunities))

    enriched: list[dict] = []
    for i, opp in enumerate(opportunities, 1):
        title = opp.get("title", f"Opportunity {i}")
        print(f"  [{i}/{len(opportunities)}] Researching: {title[:60]}...")

        try:
            keywords = _extract_keywords(opp)
            naics = opp.get("naicsCode")
            past_awards = search_usaspending(keywords, naics)

            intel = analyze_incumbent(opp, past_awards)

            # Adjust priority score based on recompete risk
            score = float(opp.get("priority_score") or 0)
            recompete_risk = intel.get("recompete_risk", "Medium")
            if recompete_risk == "Low":
                score += 10
            elif recompete_risk == "High":
                score -= 15

            enriched.append({
                **opp,
                "incumbent_intel": intel,
                "past_awards_found": len(past_awards),
                "past_awards_sample": past_awards[:3],
                "priority_score": round(score, 1),
            })

        except Exception as exc:
            logger.error("Incumbent research failed for '%s': %s", title, exc)
            enriched.append({
                **opp,
                "incumbent_intel": None,
                "past_awards_found": 0,
                "past_awards_sample": [],
            })

    # Re-sort by updated priority score
    enriched.sort(key=lambda x: float(x.get("priority_score") or 0), reverse=True)

    out_path = DATA_DIR / "opportunities_with_intel.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(enriched, f, indent=2, default=str)
    logger.info("Saved %d enriched opportunities to %s", len(enriched), out_path)

    # Find expiring contracts (recompete opportunities)
    print("\n  Searching for expiring contracts across AMMCO NAICS codes...")
    try:
        expiring = get_expiring_contracts(AMMCO_NAICS)
        exp_path = DATA_DIR / "expiring_contracts.json"
        with open(exp_path, "w", encoding="utf-8") as f:
            json.dump(expiring, f, indent=2, default=str)
        logger.info("Saved %d expiring contracts to %s", len(expiring), exp_path)
        print(f"  Found {len(expiring)} expiring contracts -> {exp_path}")
    except Exception as exc:
        logger.error("Failed to fetch expiring contracts: %s", exc)

    print(f"\nIncumbent research complete. Results saved to: {out_path}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_incumbent_research()
