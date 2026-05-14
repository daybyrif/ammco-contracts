"""
Agent: Bid Draft Generator
Produces plain-language bid/quote response drafts for BID NOW opportunities.

IMPORTANT: Drafts are for human review only. Do NOT auto-submit.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path("data")

# Update these values with actual AMMCO contact details as they change
AMMCO_PROFILE: dict = {
    "name": "AMMCO LLC",
    "uei": "EG4XRVH2YNF3",
    "cage": "10N34",
    "address": "New York, NY",
    "phone": "",
    "email": "ammco.nyc@gmail.com",
    "certifications": [
        "Small Business (SB)",
        "Small Disadvantaged Business (SDB)",
    ],
    "sam_registered": True,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fmt_deadline(raw: str) -> str:
    if not raw:
        return "See solicitation for deadline"
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(raw[: len(fmt)], fmt).replace(tzinfo=timezone.utc)
            return dt.strftime("%B %d, %Y at %I:%M %p UTC")
        except ValueError:
            continue
    return raw


def _fmt_price(val) -> str:
    try:
        return f"${float(val):,.2f}"
    except (TypeError, ValueError):
        return str(val) if val else "[INSERT QUOTED PRICE]"


def _days_until(deadline_str: str) -> int | None:
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(deadline_str[: len(fmt)], fmt).replace(tzinfo=timezone.utc)
            return (dt - datetime.now(timezone.utc)).days
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# Draft generation
# ---------------------------------------------------------------------------

def generate_bid_draft(opp: dict) -> str:
    """Generate a structured quote/bid response for a single opportunity."""
    title      = opp.get("title", "N/A")
    sol_num    = opp.get("solicitationNumber") or opp.get("noticeId", "N/A")
    agency     = opp.get("agency", "N/A")
    deadline   = _fmt_deadline(opp.get("responseDeadLine", ""))
    place      = opp.get("placeOfPerformance") or "As specified in solicitation"
    score      = opp.get("opportunity_score", 0)
    url        = opp.get("opportunityUrl", "See SAM.gov for link")

    # Items description — prefer AI-analyzed field, fall back to category
    items_needed = (
        opp.get("items_needed")
        or opp.get("plain_english_summary")
        or opp.get("_category", "the specified items").replace("_", " ")
    )

    # Pricing — prefer fully computed bid price
    bid_price = (
        opp.get("bid_price_recommendation")
        or opp.get("recommended_bid_price")
        or opp.get("estimated_unit_cost")
        or ""
    )
    price_line = (
        f"Our firm-fixed-price quote is {_fmt_price(bid_price)}, inclusive of shipping and handling."
        if bid_price
        else "Our firm-fixed-price quote is [INSERT QUOTED PRICE — verify market pricing before submitting]."
    )

    poc        = opp.get("pointOfContact") or {}
    poc_name   = poc.get("name") or "Contracting Officer"
    poc_email  = poc.get("email") or ""
    poc_line   = f"{poc_name}" + (f" <{poc_email}>" if poc_email else "")

    days_left  = _days_until(opp.get("responseDeadLine", ""))
    urgency    = f"  ⚠️  Only {days_left} day(s) remaining — act quickly!\n" if days_left is not None and days_left <= 5 else ""

    certs_block = "\n".join(f"  • {c}" for c in AMMCO_PROFILE["certifications"])

    today = datetime.now(timezone.utc).strftime("%B %d, %Y")

    draft = f"""\
================================================================================
BID DRAFT — FOR HUMAN REVIEW ONLY — DO NOT AUTO-SUBMIT
Opportunity Score: {score}/100  |  Classification: BID NOW
Generated: {today}
================================================================================

TO:      {poc_line}
AGENCY:  {agency}
RE:      {title}
SOL NO:  {sol_num}
DUE:     {deadline}
{urgency}
--------------------------------------------------------------------------------
QUOTATION / PRICE QUOTE RESPONSE
From: {AMMCO_PROFILE['name']}
UEI:  {AMMCO_PROFILE['uei']}  |  CAGE: {AMMCO_PROFILE['cage']}
Date: {today}
--------------------------------------------------------------------------------

COMPANY INTRODUCTION

{AMMCO_PROFILE['name']} is a Small Disadvantaged Business (SDB) registered federal
contractor headquartered in {AMMCO_PROFILE['address']}. We are active and in good
standing in SAM.gov (UEI: {AMMCO_PROFILE['uei']}, CAGE: {AMMCO_PROFILE['cage']}).

Certifications:
{certs_block}

We specialize in the supply and fast delivery of commercial off-the-shelf (COTS)
products to federal agencies nationwide.

--------------------------------------------------------------------------------

ABILITY TO SUPPLY

{AMMCO_PROFILE['name']} confirms our ability to supply: {items_needed}

We source from vetted commercial suppliers and can meet or exceed the quantity,
quality, and delivery requirements specified in Solicitation {sol_num}.

--------------------------------------------------------------------------------

COMPLIANCE CONFIRMATION

We hereby certify and confirm:
  ✓ Active SAM.gov registration (UEI: {AMMCO_PROFILE['uei']})
  ✓ All representations and certifications in SAM.gov are current
  ✓ We meet the set-aside eligibility requirements for this solicitation
  ✓ Products offered are commercial items per FAR Part 12
  ✓ We will comply with all packaging, labeling, and delivery requirements
  ✓ No organizational conflicts of interest (OCI)

  [REVIEW BEFORE SUBMITTING: Verify Berry Amendment, Buy American Act,
   AbilityOne, or other specific compliance requirements in the solicitation]

--------------------------------------------------------------------------------

DELIVERY

Estimated delivery: 5–10 business days after receipt of order (ARO)
Delivery location:  {place}

We confirm our ability to deliver within the required timeframe. Expedited
delivery available upon request — contact us to discuss.

--------------------------------------------------------------------------------

PRICE SUMMARY

{price_line}

Payment terms: Net 30 days (standard federal payment terms accepted).
All pricing is firm-fixed-price for the base period of performance.

  [REVIEW: Confirm final price against current eBay/Amazon/wholesale costs
   before submitting — prices fluctuate]

--------------------------------------------------------------------------------

SUBMISSION INSTRUCTIONS

Submission method: [CHECK SOLICITATION — typically SAM.gov portal, email to CO,
                    or GSA Advantage]
Direct link: {url}

Attach this quote along with:
  □ Company letterhead (print and sign, or use PDF with signature)
  □ Completed SF-1449 (if provided in solicitation)
  □ Any required product specifications or cut sheets
  □ Proof of SAM.gov registration (printout or UEI confirmation)

--------------------------------------------------------------------------------

CONTACT INFORMATION

{AMMCO_PROFILE['name']}
{AMMCO_PROFILE['address']}
Email:  {AMMCO_PROFILE['email']}
UEI:    {AMMCO_PROFILE['uei']}  |  CAGE: {AMMCO_PROFILE['cage']}

================================================================================
⚠️  FINAL CHECKLIST BEFORE SUBMITTING:
  □ Read the FULL solicitation document, not just the synopsis
  □ Verify product specs match exactly what is requested
  □ Confirm all compliance requirements (BAA, Berry, set-aside eligibility)
  □ Double-check pricing against current supplier quotes
  □ Confirm submission portal and deadline
  □ Have a manager review and sign off before sending
================================================================================
"""
    return draft.strip()


# ---------------------------------------------------------------------------
# Run function
# ---------------------------------------------------------------------------

def run() -> list[dict]:
    """
    Generate bid drafts for all BID NOW opportunities.
    Reads from the most complete available data file.
    Writes results to data/bid_drafts.json.
    """
    opportunities: list[dict] = []

    for source_file in (
        "final_opportunities.json",
        "opportunities_with_intel.json",
        "compliant_opportunities.json",
        "analyzed_opportunities.json",
        "raw_opportunities.json",
    ):
        path = DATA_DIR / source_file
        if path.exists():
            try:
                with open(path, encoding="utf-8") as f:
                    opportunities = json.load(f)
                logger.info("Bid Draft Generator: loaded %d opportunities from %s", len(opportunities), source_file)
                break
            except Exception as exc:
                logger.warning("Could not load %s: %s", source_file, exc)

    if not opportunities:
        logger.warning("No opportunity data found — no drafts generated")
        return []

    bid_now_opps = [o for o in opportunities if o.get("classification") == "BID NOW"]

    if not bid_now_opps:
        logger.info("No BID NOW opportunities — skipping draft generation")
        return []

    logger.info("Generating bid drafts for %d BID NOW opportunities", len(bid_now_opps))

    drafts: list[dict] = []
    for opp in bid_now_opps:
        uid = opp.get("solicitationNumber") or opp.get("noticeId") or "unknown"
        try:
            draft_text = generate_bid_draft(opp)
            drafts.append({
                "uid": uid,
                "title": opp.get("title", ""),
                "agency": opp.get("agency", ""),
                "classification": opp.get("classification", "BID NOW"),
                "score": opp.get("opportunity_score", 0),
                "deadline": opp.get("responseDeadLine", ""),
                "deadline_formatted": _fmt_deadline(opp.get("responseDeadLine", "")),
                "days_until_deadline": _days_until(opp.get("responseDeadLine", "")),
                "opportunity_url": opp.get("opportunityUrl", ""),
                "place_of_performance": opp.get("placeOfPerformance", ""),
                "bid_draft": draft_text,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            })
            logger.info("  Draft ready: %s", opp.get("title", uid)[:70])
        except Exception as exc:
            logger.error("  Draft failed for %s: %s", uid, exc)

    out_path = DATA_DIR / "bid_drafts.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(drafts, f, indent=2, default=str)

    logger.info("Bid Draft Generator complete: %d drafts → %s", len(drafts), out_path)
    return drafts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    drafts = run()
    print(f"\nGenerated {len(drafts)} bid drafts")
    for d in drafts:
        print(f"  [{d['score']:3d}/100] {d['title'][:65]}")
        print(f"          Deadline: {d['deadline_formatted']}")
