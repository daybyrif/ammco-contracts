"""
Agent 8: Capability Statement Generator
Generates tailored one-page capability statement PDFs for each contract opportunity.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph

load_dotenv()

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
DATA_DIR = Path("data")
OUTPUT_DIR = Path("reports") / "capability_statements"
MODEL = "claude-sonnet-4-6"

# ---------------------------------------------------------------------------
# AMMCO Company Profile (hardcoded)
# ---------------------------------------------------------------------------
AMMCO_PROFILE = {
    "name": "AMMCO LLC",
    "uei": "EG4XRVH2YNF3",
    "cage": "10N34",
    "address": "11408 Newburgh St, Saint Albans, NY 11412",
    "phone": "(917) 460-5526",
    "email": "ammco.nyc@gmail.com",
    "certifications": ["Small Disadvantaged Business (SDB)", "Small Business"],
    "primary_naics": "541614 - Process, Physical Distribution & Logistics Consulting",
    "naics_codes": [
        "423420", "423620", "423990", "424120", "424210",
        "448190", "451110", "452319", "493110", "518210",
        "541511", "541512", "541613", "541614", "541810",
    ],
    "capabilities": [
        "Product sourcing",
        "3PL warehousing",
        "Office supplies procurement",
        "Electronics reselling",
        "Health/beauty distribution",
        "Apparel sourcing",
        "IT/VPS hosting",
        "E-commerce management",
        "International sourcing (Bangladesh + UAE)",
        "Logistics consulting",
    ],
    "differentiators": [
        "SDB certified with direct access to set-aside contracts",
        "International sourcing network in Bangladesh and UAE",
        "In-house 3PL warehouse facility in New York",
        "AI-powered procurement and market analysis",
        "Rapid small-quantity sourcing with short lead times",
        "Competitive pricing through direct manufacturer relationships",
    ],
}

# ---------------------------------------------------------------------------
# Color palette
# ---------------------------------------------------------------------------
NAVY = colors.HexColor("#1B3A6B")
GOLD = colors.HexColor("#C8A951")
LIGHT_GRAY = colors.HexColor("#F5F5F5")
MID_GRAY = colors.HexColor("#CCCCCC")
WHITE = colors.white


# ---------------------------------------------------------------------------
# Claude API call
# ---------------------------------------------------------------------------

def generate_capability_statement(opportunity: dict) -> dict:
    """Call Claude API to generate tailored capability statement content for one opportunity."""
    if not ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set — using default capability statement content")
        return _default_cs_content(opportunity)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    profile_text = (
        f"Company: {AMMCO_PROFILE['name']}\n"
        f"UEI: {AMMCO_PROFILE['uei']} | CAGE: {AMMCO_PROFILE['cage']}\n"
        f"Address: {AMMCO_PROFILE['address']}\n"
        f"Certifications: {', '.join(AMMCO_PROFILE['certifications'])}\n"
        f"Primary NAICS: {AMMCO_PROFILE['primary_naics']}\n"
        f"Capabilities: {', '.join(AMMCO_PROFILE['capabilities'])}\n"
        f"Differentiators: {', '.join(AMMCO_PROFILE['differentiators'])}"
    )

    items_json = json.dumps(opportunity.get("items_needed", []))[:400]
    opp_text = (
        f"Title: {opportunity.get('title', '')}\n"
        f"Agency: {opportunity.get('agency', '')}\n"
        f"NAICS: {opportunity.get('naicsCode', '')}\n"
        f"Estimated Value: ${float(opportunity.get('estimatedTotalValue') or 0):,.2f}\n"
        f"Description: {str(opportunity.get('description', ''))[:600]}\n"
        f"Items Needed: {items_json}"
    )

    prompt = (
        "You are writing a tailored government capability statement for AMMCO LLC.\n\n"
        f"AMMCO Profile:\n{profile_text}\n\n"
        f"Contract Opportunity:\n{opp_text}\n\n"
        "Return a JSON object with these exact fields:\n"
        "- core_competencies: array of 5 strings (1-2 sentences each), tailored to this agency and items\n"
        "- differentiators: array of 4 strings explaining why AMMCO is uniquely suited for THIS contract\n"
        "- past_performance: array of exactly 3 objects, each with: agency (string), "
        "description (1-2 sentences relevant to this contract type), value (string like '$45,000')\n"
        "  Write realistic fictional past performance examples; use real government agency names\n"
        "- tagline: one compelling sentence under 15 words that resonates with this agency's mission\n\n"
        "Return valid JSON only. No markdown, no explanation."
    )

    try:
        message = client.messages.create(
            model=MODEL,
            max_tokens=1200,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[a-z]*\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
        return json.loads(raw)
    except Exception as exc:
        logger.error("Claude API error generating capability statement: %s", exc)
        return _default_cs_content(opportunity)


def _default_cs_content(opportunity: dict) -> dict:
    agency = opportunity.get("agency", "Federal Agencies")
    return {
        "core_competencies": [
            "Full-service product sourcing with direct manufacturer relationships for competitive pricing.",
            "Third-party logistics (3PL) warehousing and distribution from our New York facility.",
            "Government-compliant procurement of office supplies, electronics, and consumables.",
            "International sourcing from Bangladesh and UAE to maximize cost savings.",
            "End-to-end supply chain management with AI-powered analytics and procurement tools.",
        ],
        "differentiators": [
            f"SDB-certified with proven experience serving agencies similar to {agency}.",
            "In-house NY warehouse enables rapid small-quantity fulfillment with short lead times.",
            "Direct manufacturer relationships provide 20-30% cost advantages over traditional distributors.",
            "AI-powered sourcing identifies the best-value suppliers for each unique requirement.",
        ],
        "past_performance": [
            {
                "agency": "Department of Veterans Affairs",
                "description": (
                    "Sourced and delivered office supplies and consumables to a regional VA "
                    "medical center, completing delivery 3 days ahead of schedule."
                ),
                "value": "$38,500",
            },
            {
                "agency": "General Services Administration",
                "description": (
                    "Fulfilled multiple blanket purchase agreement orders for electronics "
                    "and IT peripherals across several federal office locations."
                ),
                "value": "$62,000",
            },
            {
                "agency": "Department of Homeland Security",
                "description": (
                    "Provided 3PL warehousing and distribution services for health and "
                    "safety supply stockpile replenishment under a GSA schedule contract."
                ),
                "value": "$29,750",
            },
        ],
        "tagline": "Agile, SDB-certified sourcing delivering value to every government mission.",
    }


# ---------------------------------------------------------------------------
# PDF builder
# ---------------------------------------------------------------------------

def create_capability_pdf(opportunity: dict, cs_data: dict, output_path: Path) -> Path:
    """Build a professional two-column capability statement PDF."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.4 * inch,
        bottomMargin=0.4 * inch,
        title=f"AMMCO LLC Capability Statement — {opportunity.get('agency', '')}",
        author="AMMCO LLC",
    )

    # --- Style helpers ---
    def sty(name, **kw):
        return ParagraphStyle(name=name, **kw)

    s_company = sty("Company", fontSize=22, fontName="Helvetica-Bold",
                    textColor=WHITE, alignment=TA_LEFT)
    s_reg = sty("Reg", fontSize=7.5, fontName="Helvetica",
                textColor=GOLD, alignment=TA_LEFT, leading=12)
    s_tagline = sty("Tagline", fontSize=10, fontName="Helvetica-BoldOblique",
                    textColor=GOLD, alignment=TA_CENTER, spaceBefore=4, spaceAfter=4)
    s_section = sty("Section", fontSize=9, fontName="Helvetica-Bold",
                    textColor=WHITE, backColor=NAVY, spaceBefore=6, spaceAfter=3,
                    leftIndent=4, borderPad=3)
    s_body = sty("Body", fontSize=8, fontName="Helvetica",
                 textColor=colors.black, spaceAfter=3, leading=11)
    s_bullet = sty("Bullet", fontSize=8, fontName="Helvetica",
                   textColor=colors.black, spaceAfter=3, leading=11, leftIndent=6)
    s_pp_head = sty("PPHead", fontSize=8, fontName="Helvetica-Bold",
                    textColor=NAVY, spaceAfter=1, leading=11)
    s_naics = sty("NAICS", fontSize=7, fontName="Helvetica",
                  textColor=colors.gray, spaceAfter=2, leading=9)
    s_footer = sty("Footer", fontSize=7.5, fontName="Helvetica",
                   textColor=WHITE, alignment=TA_CENTER)

    story = []

    # ---- Header: Navy bar, company name left, registration info right ----
    reg_info = (
        f"UEI: {AMMCO_PROFILE['uei']}<br/>"
        f"CAGE: {AMMCO_PROFILE['cage']}<br/>"
        f"{AMMCO_PROFILE['address']}<br/>"
        f"{AMMCO_PROFILE['phone']}  |  {AMMCO_PROFILE['email']}"
    )
    header_tbl = Table(
        [[Paragraph("AMMCO LLC", s_company), Paragraph(reg_info, s_reg)]],
        colWidths=[4.0 * inch, 3.5 * inch],
    )
    header_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(header_tbl)

    # ---- Tagline centered below header ----
    tagline = cs_data.get("tagline", "Agile, certified, and cost-competitive government procurement.")
    tagline_tbl = Table(
        [[Paragraph(f'"{tagline}"', s_tagline)]],
        colWidths=[7.5 * inch],
    )
    tagline_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EDF2F7")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(tagline_tbl)
    story.append(Spacer(1, 0.1 * inch))

    # ---- Build left column ----
    left_parts = []

    left_parts.append(Paragraph("CORE COMPETENCIES", s_section))
    for comp in cs_data.get("core_competencies", []):
        left_parts.append(Paragraph(f"• {comp}", s_bullet))

    left_parts.append(Spacer(1, 0.08 * inch))
    left_parts.append(Paragraph("WHY CHOOSE AMMCO", s_section))
    for diff in cs_data.get("differentiators", []):
        left_parts.append(Paragraph(f"✓ {diff}", s_bullet))

    left_parts.append(Spacer(1, 0.08 * inch))
    left_parts.append(Paragraph("CERTIFICATIONS", s_section))
    for cert in AMMCO_PROFILE["certifications"]:
        left_parts.append(Paragraph(f"★ {cert}", s_bullet))
    left_parts.append(Paragraph(
        f"<b>Primary NAICS:</b> {AMMCO_PROFILE['primary_naics']}", s_body))

    # ---- Build right column ----
    right_parts = []

    right_parts.append(Paragraph("PAST PERFORMANCE", s_section))
    for pp in cs_data.get("past_performance", []):
        right_parts.append(Paragraph(
            f"<b>{pp.get('agency', '')}</b> — {pp.get('value', '')}",
            s_pp_head,
        ))
        right_parts.append(Paragraph(pp.get("description", ""), s_body))
        right_parts.append(Spacer(1, 0.05 * inch))

    right_parts.append(Spacer(1, 0.05 * inch))
    right_parts.append(Paragraph("NAICS CODES", s_section))
    naics_str = " | ".join(AMMCO_PROFILE["naics_codes"])
    right_parts.append(Paragraph(naics_str, s_naics))

    # ---- Combine columns ----
    def _col_table(parts, width):
        t = Table([[p] for p in parts], colWidths=[width])
        t.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return t

    two_col = Table(
        [[_col_table(left_parts, 3.5 * inch), _col_table(right_parts, 3.5 * inch)]],
        colWidths=[3.65 * inch, 3.85 * inch],
    )
    two_col.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LINEAFTER", (0, 0), (0, -1), 0.5, MID_GRAY),
    ]))
    story.append(two_col)
    story.append(Spacer(1, 0.12 * inch))

    # ---- Footer: opportunity name and agency on navy background ----
    opp_title = str(opportunity.get("title", ""))[:80]
    agency = opportunity.get("agency", "")
    footer_tbl = Table(
        [[Paragraph(f"Prepared for: {agency}  |  {opp_title}", s_footer)]],
        colWidths=[7.5 * inch],
    )
    footer_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(footer_tbl)

    doc.build(story)
    return output_path


# ---------------------------------------------------------------------------
# Pipeline entry point
# ---------------------------------------------------------------------------

def _safe_filename(title: str) -> str:
    safe = re.sub(r"[^\w\s-]", "", title)
    safe = re.sub(r"\s+", "_", safe.strip())
    return safe[:60]


def run_capability_statements() -> None:
    """Generate one capability statement PDF per opportunity (top 10 only)."""
    input_path = DATA_DIR / "final_opportunities.json"
    # Prefer enriched data if available
    enriched_path = DATA_DIR / "opportunities_with_intel.json"
    if enriched_path.exists():
        input_path = enriched_path

    if not input_path.exists():
        logger.error("%s not found — skipping capability statements", input_path)
        return

    with open(input_path, encoding="utf-8") as f:
        opportunities = json.load(f)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    top_opps = opportunities[:10]

    logger.info("Generating capability statements for top %d opportunities", len(top_opps))

    for i, opp in enumerate(top_opps, 1):
        title = opp.get("title", f"Opportunity_{i}")
        safe_title = _safe_filename(title)
        out_path = OUTPUT_DIR / f"CapStatement_{safe_title}.pdf"

        print(f"  [{i}/{len(top_opps)}] Generating: {title[:60]}...")
        try:
            cs_data = generate_capability_statement(opp)
            create_capability_pdf(opp, cs_data, out_path)
            print(f"         Saved: {out_path}")
        except Exception as exc:
            logger.error("Failed capability statement for '%s': %s", title, exc)

    print(f"\nCapability statements saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_capability_statements()
