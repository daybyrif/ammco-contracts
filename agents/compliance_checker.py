"""
Agent 4: Compliance Checker
Checks each opportunity against key government procurement regulations.
Assigns GREEN / YELLOW / RED and removes RED items from the pipeline.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
DATA_DIR = Path("data")


# ---------------------------------------------------------------------------
# Keyword rule definitions
# ---------------------------------------------------------------------------

RULES = [
    {
        "name": "Buy American Act",
        "code": "BAA",
        "level": "YELLOW",
        "keywords": ["domestic", "domestically", "made in usa", "made in america", "manufactured in the us",
                     "taa compliant", "trade agreement", "berry amendment", "domestic end product"],
        "note": "Buy American Act or TAA compliance may be required. Verify country-of-origin for all items.",
    },
    {
        "name": "Berry Amendment",
        "code": "BERRY",
        "level": "YELLOW",
        "keywords": ["clothing", "textile", "uniform", "fabric", "fiber", "footwear", "boot", "shoe",
                     "apparel", "vest", "jacket", "glove", "hat", "cap", "sock", "fleece"],
        "note": "Berry Amendment may apply — clothing/textiles for DoD must be 100% US-made.",
    },
    {
        "name": "AbilityOne",
        "code": "ABILITYONE",
        "level": "YELLOW",
        "keywords": ["abilityone", "ability one", "jwod", "skilcraft", "nish", "national industries"],
        "note": "AbilityOne item — mandatory source preference may apply. Verify eligibility before bidding.",
    },
    {
        "name": "ITAR / Defense Articles",
        "code": "ITAR",
        "level": "RED",
        "keywords": ["itar", "export control", "munitions", "weapon", "firearms", "ammunition", "explosive",
                     "military grade", "classified", "controlled technology", "defense article", "arms"],
        "note": "ITAR-controlled or defense-related item. DO NOT BID without proper licensing.",
    },
    {
        "name": "FDA Regulated Items",
        "code": "FDA",
        "level": "YELLOW",
        "keywords": ["food", "supplement", "dietary supplement", "nutraceutical", "fda", "drug", "pharmaceutical",
                     "medical device", "class ii", "class iii", "510k", "prescription", "otc medication"],
        "note": "FDA-regulated item. Ensure sourcing from licensed distributors only.",
    },
    {
        "name": "Hazardous Materials",
        "code": "HAZMAT",
        "level": "YELLOW",
        "keywords": ["hazmat", "hazardous material", "chemical", "flammable", "combustible", "toxic",
                     "corrosive", "oxidizer", "compressed gas", "radioactive"],
        "note": "Potentially hazardous material — shipping and handling regulations apply.",
    },
    {
        "name": "IT / Cybersecurity Requirements",
        "code": "CYBER",
        "level": "YELLOW",
        "keywords": ["cmmc", "fisma", "fedramp", "nist sp 800", "cybersecurity", "section 889",
                     "huawei", "zte", "kaspersky", "chinese manufactured"],
        "note": "IT security compliance requirements may apply (CMMC, Section 889, FedRAMP).",
    },
]


def _check_text(text: str, keywords: list[str]) -> bool:
    text_lower = text.lower()
    return any(kw in text_lower for kw in keywords)


def _build_check_corpus(opp: dict) -> str:
    parts = [
        opp.get("title", ""),
        opp.get("description", ""),
        opp.get("plain_english_summary", ""),
        str(opp.get("compliance_flags", [])),
        opp.get("typeOfSetAside", ""),
        str(opp.get("items_needed", [])),
    ]
    return " ".join(filter(None, parts))


def check_compliance(opp: dict) -> dict:
    corpus = _build_check_corpus(opp)

    triggered: list[dict] = []
    highest_level = "GREEN"

    for rule in RULES:
        if _check_text(corpus, rule["keywords"]):
            triggered.append({
                "code": rule["code"],
                "name": rule["name"],
                "level": rule["level"],
                "note": rule["note"],
            })
            if rule["level"] == "RED":
                highest_level = "RED"
            elif rule["level"] == "YELLOW" and highest_level == "GREEN":
                highest_level = "YELLOW"

    # Existing compliance_flags from Claude analysis also factor in
    existing_flags: list[str] = opp.get("compliance_flags") or []
    flag_text = " ".join(existing_flags).lower()

    if "itar" in flag_text or "export" in flag_text:
        if highest_level != "RED":
            highest_level = "RED"
            triggered.append({
                "code": "ITAR_FLAG",
                "name": "ITAR (flagged by analysis)",
                "level": "RED",
                "note": "Claude analysis flagged ITAR or export control concerns.",
            })

    compliance_notes = [t["note"] for t in triggered] if triggered else ["No compliance issues identified."]

    return {
        **opp,
        "compliance_level": highest_level,
        "compliance_triggers": triggered,
        "compliance_notes": compliance_notes,
    }


def run_compliance_checks(opportunities: list[dict]) -> list[dict]:
    compliant: list[dict] = []
    red_count = 0

    for opp in opportunities:
        try:
            checked = check_compliance(opp)
            level = checked["compliance_level"]

            if level == "RED":
                red_count += 1
                logger.info("REMOVED (RED): %s — %s",
                            opp.get("solicitationNumber", ""), opp.get("title", "")[:60])
            else:
                compliant.append(checked)
                logger.info("%s: %s — %s",
                            level, opp.get("solicitationNumber", ""), opp.get("title", "")[:60])

        except Exception as exc:
            logger.error("Compliance check error for %s: %s", opp.get("solicitationNumber", ""), exc)
            # Default to YELLOW (needs review) rather than blocking
            compliant.append({**opp, "compliance_level": "YELLOW",
                               "compliance_triggers": [], "compliance_notes": ["Error during check — manual review required."]})

    logger.info("Compliance check complete: %d passed, %d removed (RED)", len(compliant), red_count)
    return compliant


def run(opportunities: list[dict] | None = None) -> list[dict]:
    if opportunities is None:
        path = DATA_DIR / "sourced_opportunities.json"
        if not path.exists():
            logger.error("No sourced_opportunities.json found")
            return []
        with open(path, encoding="utf-8") as f:
            opportunities = json.load(f)

    logger.info("Starting compliance checks on %d opportunities", len(opportunities))
    compliant = run_compliance_checks(opportunities)

    out_path = DATA_DIR / "compliant_opportunities.json"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(compliant, f, indent=2, default=str)

    logger.info("Compliance checker complete: %d records saved to %s", len(compliant), out_path)
    return compliant


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    results = run()
    print(f"Compliant opportunities: {len(results)}")
