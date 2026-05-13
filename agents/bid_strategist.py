"""
Agent 5: Bid Strategist
Generates bid strategy, pricing, and priority scores for each opportunity.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
DATA_DIR = Path("data")


def _parse_deadline(deadline_str: str) -> datetime | None:
    if not deadline_str:
        return None
    formats = [
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y",
    ]
    clean = str(deadline_str).split(".")[0].strip()
    for fmt in formats:
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            continue
    return None


def _format_deadline(deadline_str: str) -> str:
    dt = _parse_deadline(deadline_str)
    if dt:
        return dt.strftime("%B %d, %Y at %I:%M %p ET")
    return deadline_str or "Check solicitation"


def _days_until_deadline(deadline_str: str) -> float:
    dt = _parse_deadline(deadline_str)
    if not dt:
        return 30.0
    delta = (dt - datetime.utcnow()).total_seconds() / 86400
    return max(delta, 0.0)


def _calculate_bid_price(opp: dict) -> float:
    source_cost = float(opp.get("lowest_source_cost") or 0)
    if source_cost == 0:
        # Estimate from contract value
        contract_val = float(opp.get("estimatedTotalValue") or 0)
        source_cost = contract_val * 0.60 if contract_val else 500.0

    # Shipping estimate: 8% of source cost if not captured
    shipping = source_cost * 0.08

    # 15% profit margin + 5% contingency
    bid = (source_cost + shipping) * 1.20

    return round(bid, 2)


def _build_how_to_bid(opp: dict) -> list[str]:
    sol_num = opp.get("solicitationNumber", "TBD")
    agency = opp.get("agency", "the agency")
    deadline_fmt = _format_deadline(opp.get("responseDeadLine", ""))
    poc = opp.get("pointOfContact") or {}
    poc_email = poc.get("email", "See solicitation")

    steps = [
        f"Log in to SAM.gov at https://sam.gov and search for solicitation number: {sol_num}",
        "Download all solicitation documents and read the Statement of Work (SOW) in full",
        "Verify your SAM.gov registration is active and shows AMMCO LLC's NAICS codes",
        "Confirm you qualify for the set-aside type: " + (opp.get("typeOfSetAside") or "Open Competition"),
        f"Source all required items from eBay or approved suppliers (see Sourcing Box below)",
        "Calculate final bid: source cost + shipping + 15% profit + 5% contingency buffer",
        f"Submit your quote electronically through SAM.gov or email {poc_email} before {deadline_fmt}",
        "Include: company name, DUNS/UEI number, CAGE code, pricing breakdown, delivery timeline",
        "Set a calendar reminder 48 hours before deadline to confirm submission was received",
        "After award, send invoice Net 30 upon delivery confirmation",
    ]
    return steps


def _priority_score(opp: dict) -> float:
    """
    Composite priority score (0-100).
    Higher is better. Weighted across:
      - ROI (40%)
      - Ease / inverse difficulty (25%)
      - Compliance color (20%)
      - Deadline urgency (15%)
    """
    roi = min(float(opp.get("roi_percentage") or 0), 200) / 200  # cap at 200% ROI -> 1.0
    ease = max(0, 10 - int(opp.get("difficulty_score") or 5)) / 9  # difficulty 1 = ease 1.0

    compliance = {"GREEN": 1.0, "YELLOW": 0.6, "RED": 0.0}.get(
        opp.get("compliance_level", "YELLOW"), 0.6
    )

    days = _days_until_deadline(opp.get("responseDeadLine", ""))
    if days <= 0:
        urgency = 0.0
    elif days <= 3:
        urgency = 1.0   # very urgent — act now
    elif days <= 7:
        urgency = 0.8
    elif days <= 14:
        urgency = 0.6
    else:
        urgency = 0.3

    score = (roi * 40) + (ease * 25) + (compliance * 20) + (urgency * 15)
    return round(score, 1)


def build_strategy(opp: dict) -> dict:
    bid_price = _calculate_bid_price(opp)
    source_cost = float(opp.get("lowest_source_cost") or bid_price * 0.65)
    contract_val = float(opp.get("estimatedTotalValue") or bid_price)

    estimated_profit = bid_price - source_cost
    profit_pct = (estimated_profit / bid_price * 100) if bid_price > 0 else 0.0
    roi_pct = (estimated_profit / source_cost * 100) if source_cost > 0 else 0.0

    # Payment timeline: award + 45 days for delivery, then Net 30
    deadline = _parse_deadline(opp.get("responseDeadLine", ""))
    award_est = (deadline + timedelta(days=21)) if deadline else (datetime.utcnow() + timedelta(days=21))
    delivery_est = award_est + timedelta(days=45)
    payment_est = delivery_est + timedelta(days=30)

    recurring = str(opp.get("contract_type", "")).lower() == "recurring"
    annual_value = contract_val * 12 if recurring else 0.0

    how_to_bid = _build_how_to_bid(opp)
    priority = _priority_score(opp)

    return {
        **opp,
        "how_to_bid": how_to_bid,
        "bid_deadline": _format_deadline(opp.get("responseDeadLine", "")),
        "days_until_deadline": round(_days_until_deadline(opp.get("responseDeadLine", "")), 1),
        "bid_price_recommendation": bid_price,
        "payment_terms": "Net 30 upon delivery acceptance",
        "estimated_award_date": award_est.strftime("%B %d, %Y"),
        "estimated_payment_date": payment_est.strftime("%B %d, %Y"),
        "roi_percentage": round(roi_pct, 1),
        "total_potential_revenue": round(bid_price, 2),
        "total_estimated_profit": round(estimated_profit, 2),
        "estimated_profit_pct": round(profit_pct, 1),
        "recurring_annual_value": round(annual_value, 2) if recurring else None,
        "priority_score": priority,
    }


def run(opportunities: list[dict] | None = None) -> list[dict]:
    if opportunities is None:
        path = DATA_DIR / "compliant_opportunities.json"
        if not path.exists():
            logger.error("No compliant_opportunities.json found")
            return []
        with open(path, encoding="utf-8") as f:
            opportunities = json.load(f)

    logger.info("Building bid strategies for %d opportunities", len(opportunities))

    strategized: list[dict] = []
    for opp in opportunities:
        try:
            result = build_strategy(opp)
            strategized.append(result)
        except Exception as exc:
            logger.error("Error building strategy for %s: %s", opp.get("solicitationNumber", ""), exc)
            strategized.append(opp)

    # Sort by priority score descending
    strategized.sort(key=lambda x: float(x.get("priority_score") or 0), reverse=True)

    out_path = DATA_DIR / "final_opportunities.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(strategized, f, indent=2, default=str)

    logger.info("Bid strategist complete: %d opportunities saved to %s", len(strategized), out_path)
    return strategized


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"Strategies built for {len(results)} opportunities")
