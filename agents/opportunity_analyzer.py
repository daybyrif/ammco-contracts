"""
Agent 2: Opportunity Analyzer
Uses Claude API to analyze each contract and filter actionable opportunities.
Falls back to template-based analysis if the API is unavailable.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
DATA_DIR = Path("data")
MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = (
    "You are a government contract analyst for AMMCO LLC, a small disadvantaged business "
    "reseller in New York. Analyze this contract and return JSON only with these fields: "
    "plain_english_summary (string), "
    "items_needed (array of objects with name/quantity/unit/specs), "
    "sourceable (Yes/No/Maybe), "
    "ebay_search_terms (array of strings), "
    "estimated_unit_cost (number in USD), "
    "compliance_flags (array of strings), "
    "contract_type (one-time or recurring), "
    "difficulty_score (integer 1-10), "
    "recommended_bid_price (number in USD), "
    "estimated_profit_margin (number as percentage). "
    "Return valid JSON only. No markdown, no explanation."
)


def _build_contract_text(opp: dict) -> str:
    return (
        f"Title: {opp.get('title', '')}\n"
        f"Agency: {opp.get('agency', '')}\n"
        f"Solicitation Number: {opp.get('solicitationNumber', '')}\n"
        f"Estimated Value: ${opp.get('estimatedTotalValue', 0):,.2f}\n"
        f"Response Deadline: {opp.get('responseDeadLine', '')}\n"
        f"Set-Aside: {opp.get('typeOfSetAside', '')}\n"
        f"NAICS Code: {opp.get('naicsCode', '')}\n"
        f"Place of Performance: {opp.get('placeOfPerformance', '')}\n"
        f"Description:\n{opp.get('description', 'No description provided')}"
    )


def _template_analysis(opp: dict) -> dict:
    """Minimal rule-based fallback when Claude API is unavailable."""
    title_lower = (opp.get("title") or "").lower()
    desc_lower = (opp.get("description") or "").lower()
    val = opp.get("estimatedTotalValue", 0) or 0

    keywords_map = {
        "office supplies": ["pens", "paper", "staples", "folders", "notebooks"],
        "electronics": ["laptop", "computer", "monitor", "keyboard", "tablet"],
        "clothing": ["uniform", "shirt", "jacket", "gloves", "boots"],
        "furniture": ["chair", "desk", "table", "cabinet", "shelving"],
        "cleaning": ["mop", "cleaner", "soap", "disinfectant", "sanitizer"],
        "tools": ["drill", "wrench", "hammer", "screwdriver", "saw"],
        "medical": ["bandage", "gloves", "mask", "ppe", "first aid"],
        "janitorial": ["trash bags", "broom", "bucket", "mop", "floor wax"],
    }

    category = "general supplies"
    search_terms = []
    for cat, terms in keywords_map.items():
        if any(t in title_lower or t in desc_lower for t in terms):
            category = cat
            search_terms = [t for t in terms if t in title_lower or t in desc_lower][:3]
            break

    if not search_terms:
        search_terms = [opp.get("title", "office supplies")[:50]]

    estimated_cost = val * 0.6 if val else 1000.0
    bid_price = val * 0.85 if val else 2500.0

    return {
        "plain_english_summary": (
            f"Government contract for {category} from {opp.get('agency', 'a federal agency')}. "
            f"Estimated value ${val:,.0f}. Analysis generated via template fallback."
        ),
        "items_needed": [{"name": opp.get("title", "Supplies"), "quantity": 1, "unit": "lot", "specs": "Per solicitation"}],
        "sourceable": "Maybe",
        "ebay_search_terms": search_terms or ["office supplies"],
        "estimated_unit_cost": round(estimated_cost, 2),
        "compliance_flags": [],
        "contract_type": "one-time",
        "difficulty_score": 5,
        "recommended_bid_price": round(bid_price, 2),
        "estimated_profit_margin": 15.0,
        "_template_fallback": True,
    }


def _analyze_with_claude(client: anthropic.Anthropic, opp: dict, retries: int = 3) -> dict | None:
    contract_text = _build_contract_text(opp)

    for attempt in range(retries):
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": contract_text}],
            )
            raw_text = response.content[0].text.strip()

            # Strip markdown code fences if present
            if raw_text.startswith("```"):
                lines = raw_text.split("\n")
                raw_text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

            return json.loads(raw_text)

        except anthropic.RateLimitError:
            wait = 2 ** (attempt + 1)
            logger.warning("Claude rate limited — waiting %ds (attempt %d)", wait, attempt + 1)
            time.sleep(wait)
        except anthropic.APIError as exc:
            logger.warning("Claude API error: %s", exc)
            return None
        except json.JSONDecodeError as exc:
            logger.warning("Claude returned invalid JSON: %s", exc)
            return None

    return None


def analyze_opportunities(opportunities: list[dict]) -> list[dict]:
    """Analyze opportunities with Claude, filter to actionable ones."""
    if not ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — using template fallback for all records")
        client = None
    else:
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    analyzed: list[dict] = []

    for i, opp in enumerate(opportunities):
        logger.info("Analyzing opportunity %d/%d: %s", i + 1, len(opportunities), opp.get("title", "")[:60])

        try:
            if client:
                result = _analyze_with_claude(client, opp)
                if result is None:
                    logger.warning("Claude failed — using template fallback for: %s", opp.get("solicitationNumber", ""))
                    result = _template_analysis(opp)
            else:
                result = _template_analysis(opp)

            # Merge analysis into opportunity record
            merged = {**opp, **result}

            # Filter: keep only sourceable=Yes/Maybe AND difficulty_score <= 6
            sourceable = str(merged.get("sourceable", "No")).strip().lower()
            difficulty = int(merged.get("difficulty_score", 10))

            if sourceable in ("yes", "maybe") and difficulty <= 6:
                analyzed.append(merged)
                logger.info("  -> KEPT (sourceable=%s, difficulty=%d)", sourceable, difficulty)
            else:
                logger.info("  -> FILTERED OUT (sourceable=%s, difficulty=%d)", sourceable, difficulty)

            # Polite pause between Claude calls
            if client and i < len(opportunities) - 1:
                time.sleep(0.5)

        except Exception as exc:
            logger.error("Unexpected error analyzing %s: %s", opp.get("solicitationNumber", ""), exc)
            continue

    return analyzed


def run(opportunities: list[dict] | None = None) -> list[dict]:
    if opportunities is None:
        raw_path = DATA_DIR / "raw_opportunities.json"
        if not raw_path.exists():
            logger.error("No raw_opportunities.json found — run contract_scout first")
            return []
        with open(raw_path, encoding="utf-8") as f:
            opportunities = json.load(f)

    logger.info("Starting opportunity analysis on %d records", len(opportunities))
    analyzed = analyze_opportunities(opportunities)

    out_path = DATA_DIR / "analyzed_opportunities.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(analyzed, f, indent=2, default=str)

    logger.info("Opportunity analyzer complete: %d actionable opportunities saved to %s",
                len(analyzed), out_path)
    return analyzed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"Analyzed: {len(results)} actionable opportunities")
