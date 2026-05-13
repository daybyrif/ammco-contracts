"""
Agent 6: PDF Report Generator
Produces a professional PDF report using reportlab.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable, Image, KeepTogether, PageBreak, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

load_dotenv()

logger = logging.getLogger(__name__)

DATA_DIR = Path("data")
REPORTS_DIR = Path(os.getenv("REPORT_OUTPUT_DIR", "./reports"))

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
NAVY = colors.HexColor("#1B2A4A")
GOLD = colors.HexColor("#C8A951")
LIGHT_GRAY = colors.HexColor("#F5F5F5")
MID_GRAY = colors.HexColor("#CCCCCC")
GREEN_COLOR = colors.HexColor("#2D7D46")
YELLOW_COLOR = colors.HexColor("#B8860B")
RED_COLOR = colors.HexColor("#C0392B")
WHITE = colors.white


# ---------------------------------------------------------------------------
# Style helpers
# ---------------------------------------------------------------------------

def _styles():
    base = getSampleStyleSheet()

    def add(name, **kwargs):
        base.add(ParagraphStyle(name=name, **kwargs))

    add("AMMCOTitle",
        fontSize=28, fontName="Helvetica-Bold", textColor=WHITE,
        spaceAfter=4, alignment=TA_CENTER)
    add("AMMCOSubtitle",
        fontSize=12, fontName="Helvetica", textColor=GOLD,
        spaceAfter=2, alignment=TA_CENTER)
    add("SectionHeader",
        fontSize=11, fontName="Helvetica-Bold", textColor=WHITE,
        spaceAfter=4, spaceBefore=8, backColor=NAVY,
        leftIndent=6, rightIndent=6, borderPad=4)
    add("BodyText2",
        fontSize=9, fontName="Helvetica", textColor=colors.black,
        spaceAfter=3, leading=13)
    add("BoldLabel",
        fontSize=9, fontName="Helvetica-Bold", textColor=NAVY, spaceAfter=2)
    add("DeadlineText",
        fontSize=14, fontName="Helvetica-Bold", textColor=RED_COLOR,
        alignment=TA_CENTER, spaceAfter=4)
    add("TopPickTitle",
        fontSize=10, fontName="Helvetica-Bold", textColor=NAVY, spaceAfter=2)
    add("TopPickBody",
        fontSize=9, fontName="Helvetica", textColor=colors.black,
        spaceAfter=3, leading=12)
    add("ChecklistItem",
        fontSize=10, fontName="Helvetica", textColor=colors.black,
        spaceAfter=6, leading=14)
    add("SmallGray",
        fontSize=8, fontName="Helvetica", textColor=colors.gray,
        spaceAfter=2)

    return base


# ---------------------------------------------------------------------------
# Reusable table styles
# ---------------------------------------------------------------------------

def _box_style(bg=LIGHT_GRAY):
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.5, MID_GRAY),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ])


def _items_table_style():
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, MID_GRAY),
        ("BACKGROUND", (0, 1), (-1, -1), LIGHT_GRAY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ])


# ---------------------------------------------------------------------------
# Header / footer callback
# ---------------------------------------------------------------------------

class _PageTemplate:
    def __init__(self, title: str):
        self.title = title
        self.page_count = 0

    def __call__(self, canvas, doc):
        canvas.saveState()
        w, h = letter

        # Top header bar
        canvas.setFillColor(NAVY)
        canvas.rect(0, h - 36, w, 36, fill=1, stroke=0)
        canvas.setFillColor(GOLD)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(0.4 * inch, h - 24, "AMMCO LLC | Government Contract Intelligence")
        canvas.setFillColor(WHITE)
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(w - 0.4 * inch, h - 24,
                               f"{self.title}  |  Page {doc.page}")

        # Bottom footer bar
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, w, 22, fill=1, stroke=0)
        canvas.setFillColor(GOLD)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(0.4 * inch, 7,
                          "CONFIDENTIAL — FOR AMMCO LLC INTERNAL USE ONLY")
        canvas.setFillColor(WHITE)
        canvas.drawRightString(w - 0.4 * inch, 7,
                               f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")

        canvas.restoreState()


# ---------------------------------------------------------------------------
# Executive summary page
# ---------------------------------------------------------------------------

def _exec_summary(opportunities: list[dict], styles) -> list:
    today = datetime.utcnow().strftime("%B %d, %Y")
    total_rev = sum(float(o.get("total_potential_revenue") or 0) for o in opportunities)
    total_profit = sum(float(o.get("total_estimated_profit") or 0) for o in opportunities)
    green_cnt = sum(1 for o in opportunities if o.get("compliance_level") == "GREEN")
    yellow_cnt = sum(1 for o in opportunities if o.get("compliance_level") == "YELLOW")

    story = []

    # Title block
    header_data = [[Paragraph("AMMCO LLC", styles["AMMCOTitle"]),
                    Paragraph("Government Contract Intelligence Report", styles["AMMCOSubtitle"]),
                    Paragraph(today, styles["AMMCOSubtitle"])]]
    header_tbl = Table([
        [Paragraph("AMMCO LLC", styles["AMMCOTitle"])],
        [Paragraph("Government Contract Intelligence Report", styles["AMMCOSubtitle"])],
        [Paragraph(today, styles["AMMCOSubtitle"])],
    ], colWidths=[7.5 * inch])
    header_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 0.2 * inch))

    # KPI row
    kpi_data = [
        [
            Paragraph(f"<b>{len(opportunities)}</b><br/>Opportunities", styles["BodyText2"]),
            Paragraph(f"<b>${total_rev:,.0f}</b><br/>Total Revenue Potential", styles["BodyText2"]),
            Paragraph(f"<b>${total_profit:,.0f}</b><br/>Estimated Profit", styles["BodyText2"]),
            Paragraph(f"<b>{green_cnt} GREEN / {yellow_cnt} YELLOW</b><br/>Compliance Status", styles["BodyText2"]),
        ]
    ]
    kpi_tbl = Table(kpi_data, colWidths=[1.8 * inch] * 4)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GRAY),
        ("BOX", (0, 0), (-1, -1), 1, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, MID_GRAY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 0.2 * inch))

    # Top 3 picks
    story.append(Paragraph("TOP OPPORTUNITIES", styles["SectionHeader"]))
    story.append(Spacer(1, 0.05 * inch))

    top3 = opportunities[:3]
    for rank, opp in enumerate(top3, 1):
        revenue = float(opp.get("total_potential_revenue") or 0)
        profit = float(opp.get("total_estimated_profit") or 0)
        deadline = opp.get("bid_deadline") or opp.get("responseDeadLine") or "TBD"
        compliance = opp.get("compliance_level", "YELLOW")
        comp_color = {"GREEN": GREEN_COLOR, "YELLOW": YELLOW_COLOR, "RED": RED_COLOR}.get(compliance, YELLOW_COLOR)

        pick_data = [[
            Paragraph(f"#{rank}", styles["BoldLabel"]),
            Paragraph(f"<b>{opp.get('title', 'Untitled')[:80]}</b>", styles["TopPickTitle"]),
            Paragraph(f"<font color='#{comp_color.hexval()[2:]}'>●</font> {compliance}", styles["BodyText2"]),
        ], [
            "",
            Paragraph((opp.get("plain_english_summary") or opp.get("description", ""))[:350], styles["TopPickBody"]),
            Paragraph(f"Revenue: <b>${revenue:,.0f}</b><br/>Profit: <b>${profit:,.0f}</b><br/>Deadline: {deadline}", styles["TopPickBody"]),
        ]]
        pick_tbl = Table(pick_data, colWidths=[0.4 * inch, 4.5 * inch, 2.6 * inch])
        pick_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GRAY),
            ("BOX", (0, 0), (-1, -1), 0.5, MID_GRAY),
            ("SPAN", (0, 0), (0, 1)),
            ("VALIGN", (0, 0), (0, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story.append(pick_tbl)
        story.append(Spacer(1, 0.08 * inch))

    # Compliance summary
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("COMPLIANCE SUMMARY", styles["SectionHeader"]))
    comp_data = [
        [Paragraph(f"<font color='green'>●</font> GREEN — No issues: {green_cnt} opportunities", styles["BodyText2"])],
        [Paragraph(f"<font color='#B8860B'>●</font> YELLOW — Review needed: {yellow_cnt} opportunities", styles["BodyText2"])],
    ]
    comp_tbl = Table(comp_data, colWidths=[7.5 * inch])
    comp_tbl.setStyle(_box_style())
    story.append(comp_tbl)

    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Single opportunity page
# ---------------------------------------------------------------------------

def _opportunity_page(opp: dict, styles, idx: int, total: int) -> list:
    story = []

    # ---- Contract Header ----
    set_aside = opp.get("typeOfSetAside") or "Open Competition"
    header_data = [
        [Paragraph(f"<b>{opp.get('title', 'Untitled Contract')}</b>", ParagraphStyle(
            "OppTitle", fontSize=13, fontName="Helvetica-Bold", textColor=WHITE,
            leading=16, spaceAfter=0))],
        [Paragraph(
            f"Agency: {opp.get('agency', 'N/A')}  |  "
            f"Sol#: {opp.get('solicitationNumber', 'N/A')}  |  "
            f"Set-Aside: {set_aside}  |  "
            f"Opportunity {idx} of {total}",
            ParagraphStyle("OppSub", fontSize=8, fontName="Helvetica", textColor=GOLD, spaceAfter=0)
        )],
    ]
    hdr_tbl = Table(header_data, colWidths=[7.5 * inch])
    hdr_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 0.08 * inch))

    # ---- Summary Box ----
    summary = opp.get("plain_english_summary") or opp.get("description") or "No summary available."
    summary_data = [[
        Paragraph("<b>PLAIN ENGLISH SUMMARY</b>", styles["BoldLabel"]),
    ], [
        Paragraph(str(summary)[:1500], styles["BodyText2"]),
    ]]
    s_tbl = Table(summary_data, colWidths=[7.5 * inch])
    s_tbl.setStyle(_box_style())
    story.append(s_tbl)
    story.append(Spacer(1, 0.08 * inch))

    # ---- Items Table ----
    items = opp.get("items_needed") or []
    if items:
        story.append(Paragraph("ITEMS NEEDED", styles["SectionHeader"]))
        item_rows = [["Item Name", "Qty", "Unit", "Specifications"]]
        for item in items:
            item_rows.append([
                str(item.get("name", ""))[:50],
                str(item.get("quantity", 1)),
                str(item.get("unit", "ea")),
                str(item.get("specs", "Per SOW"))[:80],
            ])
        items_tbl = Table(item_rows, colWidths=[2.8 * inch, 0.6 * inch, 0.8 * inch, 3.3 * inch])
        items_tbl.setStyle(_items_table_style())
        story.append(items_tbl)
        story.append(Spacer(1, 0.08 * inch))

    # ---- Sourcing Box ----
    story.append(Paragraph("EBAY SOURCING", styles["SectionHeader"]))
    ebay_results = opp.get("ebay_results") or []
    source_rows = [["Source", "Price", "Shipping", "Total", "URL"]]
    if ebay_results:
        for listing in ebay_results[:2]:
            price = float(listing.get("price") or 0)
            ship = float(listing.get("shipping_cost") or 0)
            url = str(listing.get("url") or "")[:60]
            source_rows.append([
                str(listing.get("title") or "")[:40],
                f"${price:.2f}",
                f"${ship:.2f}" if ship > 0 else "Free",
                f"${price + ship:.2f}",
                url,
            ])
    else:
        # Fallback URLs
        source_rows.append(["No eBay listings found — manual search required", "", "", "", ""])
        ebay_url = opp.get("ebay_url", "")
        amazon_url = opp.get("amazon_url", "")
        if ebay_url:
            source_rows.append(["eBay Search URL:", "", "", "", ebay_url[:60]])
        if amazon_url:
            source_rows.append(["Amazon Search URL:", "", "", "", amazon_url[:60]])

    src_tbl = Table(source_rows,
                    colWidths=[2.0 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch, 3.1 * inch])
    src_tbl.setStyle(_items_table_style())
    story.append(src_tbl)

    lowest = float(opp.get("lowest_source_cost") or 0)
    if lowest > 0:
        story.append(Paragraph(
            f"Estimated Source Cost (lowest): <b>${lowest:,.2f}</b>",
            styles["BoldLabel"]))
    story.append(Spacer(1, 0.08 * inch))

    # ---- Financials + Compliance side-by-side ----
    bid_price = float(opp.get("bid_price_recommendation") or 0)
    profit = float(opp.get("total_estimated_profit") or 0)
    roi = float(opp.get("roi_percentage") or 0)
    pay_date = opp.get("estimated_payment_date") or "TBD"
    annual_val = opp.get("recurring_annual_value")
    contract_val = float(opp.get("estimatedTotalValue") or bid_price)

    financials_content = (
        f"<b>Contract Value:</b> ${contract_val:,.2f}<br/>"
        f"<b>Our Bid Price:</b> ${bid_price:,.2f}<br/>"
        f"<b>Est. Profit:</b> ${profit:,.2f}  "
        f"({float(opp.get('estimated_profit_pct') or 0):.1f}%)<br/>"
        f"<b>ROI:</b> {roi:.1f}%<br/>"
        f"<b>Payment Terms:</b> {opp.get('payment_terms', 'Net 30')}<br/>"
        f"<b>Est. Payment Date:</b> {pay_date}"
    )
    if annual_val and float(annual_val) > 0:
        financials_content += f"<br/><b>Annual Recurring Value:</b> ${float(annual_val):,.2f}"

    compliance = opp.get("compliance_level", "YELLOW")
    compliance_bg = {"GREEN": colors.HexColor("#D5F5E3"),
                     "YELLOW": colors.HexColor("#FEF9E7"),
                     "RED": colors.HexColor("#FADBD8")}.get(compliance, colors.HexColor("#FEF9E7"))
    compliance_text_color = {"GREEN": GREEN_COLOR, "YELLOW": YELLOW_COLOR, "RED": RED_COLOR}.get(compliance, YELLOW_COLOR)
    notes = "<br/>".join(opp.get("compliance_notes") or ["No issues identified."])

    fin_comp_data = [[
        Paragraph("<b>FINANCIALS</b>", styles["BoldLabel"]),
        Paragraph(f"<b>COMPLIANCE: {compliance}</b>", ParagraphStyle(
            "CompHead", fontSize=9, fontName="Helvetica-Bold", textColor=compliance_text_color)),
    ], [
        Paragraph(financials_content, styles["BodyText2"]),
        Paragraph(notes, styles["BodyText2"]),
    ]]

    fin_comp_tbl = Table(fin_comp_data, colWidths=[3.7 * inch, 3.8 * inch])
    fin_comp_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_GRAY),
        ("BACKGROUND", (0, 1), (0, 1), LIGHT_GRAY),
        ("BACKGROUND", (1, 1), (1, 1), compliance_bg),
        ("BOX", (0, 0), (-1, -1), 0.5, MID_GRAY),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, MID_GRAY),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(fin_comp_tbl)
    story.append(Spacer(1, 0.08 * inch))

    # ---- Incumbent Intel ----
    intel = opp.get("incumbent_intel")
    if intel:
        INTEL_BG = colors.HexColor("#EBF5FB")
        INTEL_BORDER = colors.HexColor("#2E86C1")

        incumbent = intel.get("incumbent", "Unknown")
        comp_level = intel.get("competition_level", "Medium")
        recompete = intel.get("recompete_risk", "Medium")
        win_strat = intel.get("win_strategy", "")
        price_to_beat = intel.get("price_to_beat")
        our_adv = intel.get("our_advantage", "")

        price_str = f"${float(price_to_beat):,.0f}" if price_to_beat else "Unknown"

        comp_colors_map = {"Low": GREEN_COLOR, "Medium": YELLOW_COLOR, "High": RED_COLOR}
        comp_text_color = comp_colors_map.get(comp_level, YELLOW_COLOR)
        recompete_text_color = comp_colors_map.get(recompete, YELLOW_COLOR)

        intel_content = (
            f"<b>Incumbent:</b> {incumbent}  |  "
            f"<b>Competition:</b> <font color='#{comp_text_color.hexval()[2:]}'>{comp_level}</font>  |  "
            f"<b>Recompete Risk:</b> <font color='#{recompete_text_color.hexval()[2:]}'>{recompete}</font>  |  "
            f"<b>Price to Beat:</b> {price_str}<br/>"
            f"<b>Win Strategy:</b> {win_strat}<br/>"
            f"<b>Our Advantage:</b> {our_adv}"
        )

        intel_header = Table(
            [[Paragraph("INCUMBENT INTEL", ParagraphStyle(
                "IntelHead", fontSize=9, fontName="Helvetica-Bold",
                textColor=WHITE, spaceAfter=0))]],
            colWidths=[7.5 * inch],
        )
        intel_header.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), INTEL_BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        intel_body = Table(
            [[Paragraph(intel_content, styles["BodyText2"])]],
            colWidths=[7.5 * inch],
        )
        intel_body.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), INTEL_BG),
            ("BOX", (0, 0), (-1, -1), 0.5, INTEL_BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(intel_header)
        story.append(intel_body)
        story.append(Spacer(1, 0.08 * inch))

    # ---- How To Bid ----
    story.append(Paragraph("HOW TO BID", styles["SectionHeader"]))
    steps = opp.get("how_to_bid") or ["See solicitation on SAM.gov for instructions."]
    bid_rows = [[Paragraph(f"{i+1}. {step}", styles["BodyText2"])] for i, step in enumerate(steps)]
    bid_tbl = Table(bid_rows, colWidths=[7.5 * inch])
    bid_tbl.setStyle(_box_style())
    story.append(bid_tbl)
    story.append(Spacer(1, 0.08 * inch))

    # ---- Deadline ----
    deadline_display = opp.get("bid_deadline") or opp.get("responseDeadLine") or "CHECK SOLICITATION"
    days_left = float(opp.get("days_until_deadline") or 0)
    days_label = f"({days_left:.0f} days remaining)" if days_left > 0 else "(URGENT — CHECK NOW)"

    deadline_data = [[Paragraph(
        f"DEADLINE: {deadline_display}<br/>{days_label}",
        styles["DeadlineText"]
    )]]
    dl_tbl = Table(deadline_data, colWidths=[7.5 * inch])
    dl_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 2, RED_COLOR),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FADBD8")),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(dl_tbl)
    story.append(Spacer(1, 0.08 * inch))

    # ---- Point of Contact ----
    poc = opp.get("pointOfContact") or {}
    poc_name = poc.get("name") or "See SAM.gov"
    poc_email = poc.get("email") or "See SAM.gov"
    poc_phone = poc.get("phone") or "See SAM.gov"
    poc_data = [[Paragraph(
        f"<b>Point of Contact:</b> {poc_name}  |  "
        f"<b>Email:</b> {poc_email}  |  "
        f"<b>Phone:</b> {poc_phone}",
        styles["BodyText2"]
    )]]
    poc_tbl = Table(poc_data, colWidths=[7.5 * inch])
    poc_tbl.setStyle(_box_style(LIGHT_GRAY))
    story.append(poc_tbl)

    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Action checklist page
# ---------------------------------------------------------------------------

def _checklist_page(opportunities: list[dict], styles) -> list:
    story = []

    hdr = Table([[Paragraph("ACTION CHECKLIST", ParagraphStyle(
        "CLHead", fontSize=16, fontName="Helvetica-Bold", textColor=WHITE, alignment=TA_CENTER
    ))]], colWidths=[7.5 * inch])
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph(
        "Review each opportunity and mark your decision. Bid decisions are due before the deadline shown.",
        styles["BodyText2"]
    ))
    story.append(Spacer(1, 0.1 * inch))

    rows = [["#", "Contract Title", "Agency", "Bid Price", "Deadline", "Bid", "Pass", "Research"]]
    for i, opp in enumerate(opportunities, 1):
        bid_price = float(opp.get("bid_price_recommendation") or 0)
        deadline = (opp.get("bid_deadline") or opp.get("responseDeadLine") or "TBD")[:20]
        rows.append([
            str(i),
            str(opp.get("title") or "")[:45],
            str(opp.get("agency") or "")[:25],
            f"${bid_price:,.0f}",
            deadline,
            "☐",
            "☐",
            "☐",
        ])

    cl_tbl = Table(rows, colWidths=[
        0.3 * inch, 2.6 * inch, 1.5 * inch, 0.8 * inch, 1.3 * inch,
        0.35 * inch, 0.35 * inch, 0.55 * inch,
    ])
    cl_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.3, MID_GRAY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
        ("ALIGN", (5, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(cl_tbl)

    story.append(Spacer(1, 0.2 * inch))
    story.append(HRFlowable(width="100%", thickness=1, color=NAVY))
    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph(
        "AMMCO LLC  |  ammco.nyc@gmail.com  |  New York, NY  |  SAM.gov Registered Small Disadvantaged Business",
        ParagraphStyle("Footer2", fontSize=8, fontName="Helvetica",
                       textColor=colors.gray, alignment=TA_CENTER)
    ))

    return story


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def generate_report(opportunities: list[dict], output_dir: Path | None = None) -> Path:
    if output_dir is None:
        output_dir = REPORTS_DIR

    output_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.utcnow().strftime("%Y-%m-%d")
    filename = output_dir / f"AMMCO_Contracts_{date_str}.pdf"

    styles = _styles()
    doc = SimpleDocTemplate(
        str(filename),
        pagesize=letter,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.4 * inch,
        title=f"AMMCO LLC Contract Report {date_str}",
        author="AMMCO LLC Contract Intelligence System",
    )

    page_cb = _PageTemplate(f"Contract Report — {date_str}")
    story = []

    # Page 1: Executive Summary
    story.extend(_exec_summary(opportunities, styles))

    # One page per opportunity
    for i, opp in enumerate(opportunities, 1):
        story.extend(_opportunity_page(opp, styles, i, len(opportunities)))

    # Final page: Action Checklist
    story.extend(_checklist_page(opportunities, styles))

    doc.build(story, onFirstPage=page_cb, onLaterPages=page_cb)

    logger.info("PDF report saved to: %s", filename)
    return filename


def run(opportunities: list[dict] | None = None) -> Path | None:
    if opportunities is None:
        # Prefer enriched data with incumbent intel when available
        path = DATA_DIR / "opportunities_with_intel.json"
        if not path.exists():
            path = DATA_DIR / "final_opportunities.json"
        if not path.exists():
            logger.error("No opportunities JSON found (tried opportunities_with_intel.json and final_opportunities.json)")
            return None
        logger.info("Loading opportunities from %s", path)
        with open(path, encoding="utf-8") as f:
            opportunities = json.load(f)

    if not opportunities:
        logger.warning("No opportunities to report on — generating empty report")

    logger.info("Generating PDF report for %d opportunities", len(opportunities))
    return generate_report(opportunities)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    out = run()
    if out:
        print(f"Report generated: {out}")
