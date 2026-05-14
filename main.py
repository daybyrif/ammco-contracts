"""
AMMCO LLC Government Contract Intelligence — Orchestrator
Runs all agents in sequence and emails the resulting report.

Usage:
  python main.py                          # single run, default params
  python main.py --days 3 --min 2000 --max 25000
  python main.py --schedule daily         # run at 06:00 every day
"""

import argparse
import json
import logging
import os
import smtplib
import sys
import time
from datetime import datetime, timezone
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import colorlog
import schedule
from dotenv import load_dotenv

load_dotenv()

# Ensure project dirs exist before importing agents
for _d in ("data", "reports", "logs", "tasks", "config"):
    Path(_d).mkdir(parents=True, exist_ok=True)

from agents import (  # noqa: E402 — dirs must exist first
    bid_draft_generator,
    bid_strategist,
    capability_statement,
    compliance_checker,
    contract_scout,
    ebay_sourcer,
    incumbent_researcher,
    opportunity_analyzer,
    report_generator,
)
from agents.opportunity_tracker import OpportunityTracker

EMAIL_TO   = os.getenv("EMAIL_TO", "ammco.nyc@gmail.com")
SMTP_HOST  = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT  = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER  = os.getenv("SMTP_USER", "")
SMTP_PASS  = os.getenv("SMTP_PASS", "")

LOG_FILE = Path("logs") / "pipeline.log"


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def _setup_logging(verbose: bool = False) -> logging.Logger:
    level = logging.DEBUG if verbose else logging.INFO

    handler = colorlog.StreamHandler()
    handler.setFormatter(colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s [%(levelname)s]%(reset)s %(message)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG": "cyan", "INFO": "green",
            "WARNING": "yellow", "ERROR": "red", "CRITICAL": "bold_red",
        },
    ))

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)
    root.addHandler(file_handler)
    return logging.getLogger("orchestrator")


# ---------------------------------------------------------------------------
# Email helpers
# ---------------------------------------------------------------------------

def _days_label(deadline_str: str) -> str:
    """Return a short human-readable deadline label."""
    if not deadline_str:
        return "Unknown deadline"
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(deadline_str[: len(fmt)], fmt).replace(tzinfo=timezone.utc)
            days = (dt - datetime.now(timezone.utc)).days
            label = dt.strftime("%b %d")
            if days < 0:
                return f"{label} (EXPIRED)"
            if days == 0:
                return f"{label} (TODAY)"
            return f"{label} ({days}d)"
        except ValueError:
            continue
    return deadline_str[:10]


def _build_email_body(final_opps: list[dict], drafts: list[dict]) -> str:
    """Build a structured plain-text email body with all key sections."""
    today = datetime.now(timezone.utc).strftime("%B %d, %Y")

    bid_now  = [o for o in final_opps if o.get("classification") == "BID NOW"]
    review   = [o for o in final_opps if o.get("classification") == "REVIEW MANUALLY"]
    research = [o for o in final_opps if o.get("classification") == "RESEARCH ONLY"]
    skip     = [o for o in final_opps if o.get("classification") == "SKIP"]

    # Opportunities with deadlines in the next 7 days
    urgent: list[dict] = []
    for o in final_opps:
        dl = o.get("responseDeadLine", "")
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(dl[: len(fmt)], fmt).replace(tzinfo=timezone.utc)
                days = (dt - datetime.now(timezone.utc)).days
                if 0 <= days <= 7:
                    urgent.append(o)
                break
            except ValueError:
                continue

    lines: list[str] = []
    sep = "=" * 72

    lines += [
        sep,
        f"AMMCO CONTRACT INTELLIGENCE REPORT — {today}",
        sep,
        "",
        f"  Total opportunities found : {len(final_opps)}",
        f"  BID NOW                  : {len(bid_now)}",
        f"  REVIEW MANUALLY          : {len(review)}",
        f"  RESEARCH ONLY            : {len(research)}",
        f"  SKIP                     : {len(skip)}",
        f"  Deadlines within 7 days  : {len(urgent)}",
        "",
    ]

    # ---- Section 1: BID NOW ------------------------------------------------
    lines += [sep, "SECTION 1: BID NOW OPPORTUNITIES (top 5)", sep, ""]
    top_bid = bid_now[:5]
    if top_bid:
        for i, o in enumerate(top_bid, 1):
            val = o.get("estimatedTotalValue", 0)
            val_str = f"${val:,.0f}" if val else "Unknown"
            lines += [
                f"  {i}. {o.get('title', 'N/A')}",
                f"     Agency   : {o.get('agency', 'N/A')}",
                f"     Score    : {o.get('opportunity_score', 0)}/100",
                f"     Value    : {val_str}",
                f"     Deadline : {_days_label(o.get('responseDeadLine', ''))}",
                f"     Set-aside: {o.get('typeOfSetAside', 'N/A')}",
                f"     Location : {o.get('placeOfPerformance', 'N/A')}",
                f"     Link     : {o.get('opportunityUrl', 'See SAM.gov')}",
                f"     Why good : {'; '.join(o.get('score_positive_reasons', [])[:3])}",
                "",
            ]
    else:
        lines += ["  No BID NOW opportunities found today.", ""]

    # ---- Section 2: REVIEW -------------------------------------------------
    lines += [sep, "SECTION 2: REVIEW MANUALLY (top 10)", sep, ""]
    top_review = review[:10]
    if top_review:
        for i, o in enumerate(top_review, 1):
            val = o.get("estimatedTotalValue", 0)
            val_str = f"${val:,.0f}" if val else "Unknown"
            lines += [
                f"  {i}. {o.get('title', 'N/A')}",
                f"     Agency   : {o.get('agency', 'N/A')}",
                f"     Score    : {o.get('opportunity_score', 0)}/100",
                f"     Value    : {val_str}",
                f"     Deadline : {_days_label(o.get('responseDeadLine', ''))}",
                f"     Link     : {o.get('opportunityUrl', 'See SAM.gov')}",
                "",
            ]
    else:
        lines += ["  No REVIEW MANUALLY opportunities today.", ""]

    # ---- Section 3: Upcoming deadlines ------------------------------------
    lines += [sep, "SECTION 3: DEADLINES IN THE NEXT 7 DAYS", sep, ""]
    if urgent:
        for o in sorted(urgent, key=lambda x: x.get("responseDeadLine", "")):
            lines.append(
                f"  {_days_label(o.get('responseDeadLine', '')):18s} "
                f"[{o.get('classification', '?'):20s}] "
                f"score={o.get('opportunity_score', 0):3d}  "
                f"{o.get('title', 'N/A')[:45]}"
            )
        lines.append("")
    else:
        lines += ["  No urgent deadlines in the next 7 days.", ""]

    # ---- Section 4: Skipped -----------------------------------------------
    lines += [sep, "SECTION 4: SKIPPED OPPORTUNITIES (sample reasons)", sep, ""]
    if skip:
        for o in skip[:8]:
            reason = o.get("skip_reason") or "; ".join(o.get("score_negative_reasons", [])[:2]) or "Score too low"
            lines.append(f"  • {o.get('title', 'N/A')[:55]}")
            lines.append(f"    Reason: {reason}")
        if len(skip) > 8:
            lines.append(f"  ... and {len(skip) - 8} more skipped.")
        lines.append("")
    else:
        lines += ["  No opportunities skipped.", ""]

    # ---- Section 5: Bid drafts --------------------------------------------
    lines += [sep, "SECTION 5: BID STATEMENT DRAFTS (BID NOW items)", sep, ""]
    if drafts:
        lines.append("  Full drafts are in data/bid_drafts.json")
        lines.append("  Below is a brief summary of each draft prepared:")
        lines.append("")
        for d in drafts:
            lines += [
                f"  Solicitation: {d.get('uid', 'N/A')}",
                f"  Title       : {d.get('title', 'N/A')}",
                f"  Agency      : {d.get('agency', 'N/A')}",
                f"  Deadline    : {d.get('deadline_formatted', 'N/A')}",
                f"  URL         : {d.get('opportunity_url', 'See SAM.gov')}",
                "",
                "  --- Draft preview (first 400 chars) ---",
                d.get("bid_draft", "")[:400] + "...",
                "",
                "  " + "-" * 60,
                "",
            ]
    else:
        lines += ["  No BID NOW opportunities — no drafts generated.", ""]

    lines += [
        sep,
        "IMPORTANT: This report is for analysis only.",
        "Do NOT submit any bids without full human review.",
        "All bid drafts require review before submission.",
        sep,
        "",
        "AMMCO Contract Intelligence System",
        "Powered by Claude AI + SAM.gov",
    ]

    return "\n".join(lines)


def send_email(pdf_path: Path | None, final_opps: list[dict], drafts: list[dict]) -> bool:
    if not SMTP_USER or not SMTP_PASS:
        logger.warning("SMTP credentials not configured — skipping email delivery")
        logger.info("Set SMTP_USER and SMTP_PASS in .env to enable email")
        return False

    today = datetime.now(timezone.utc).strftime("%B %d, %Y")
    bid_now_count = sum(1 for o in final_opps if o.get("classification") == "BID NOW")
    subject = (
        f"AMMCO Contract Report — {today} "
        f"({len(final_opps)} opps | {bid_now_count} BID NOW)"
    )

    body = _build_email_body(final_opps, drafts)

    msg = MIMEMultipart()
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL_TO
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    if pdf_path and pdf_path.exists():
        with open(pdf_path, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f"attachment; filename={pdf_path.name}")
            msg.attach(part)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_USER, EMAIL_TO, msg.as_string())
        logger.info("Email sent to %s", EMAIL_TO)
        return True
    except Exception as exc:
        logger.error("Email delivery failed: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Pipeline runner
# ---------------------------------------------------------------------------

def _banner(msg: str) -> None:
    width = 64
    logger.info("=" * width)
    logger.info("  %s", msg)
    logger.info("=" * width)


def run_pipeline(days_back: int = 3, min_value: int = 2_000, max_value: int = 25_000) -> bool:
    start = time.time()
    _banner(f"AMMCO Pipeline  —  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    pdf_path: Path | None = None
    final_opps: list[dict] = []
    drafts: list[dict] = []

    # ------------------------------------------------------------------ #
    # Agent 1: Contract Scout
    # ------------------------------------------------------------------ #
    _banner("Agent 1/9: Contract Scout — SAM.gov search + scoring")
    try:
        raw_opps = contract_scout.run(days_back=days_back, min_value=min_value, max_value=max_value)
        bid_now_raw = sum(1 for o in raw_opps if o.get("classification") == "BID NOW")
        logger.info("Agent 1 done: %d opps | %d BID NOW", len(raw_opps), bid_now_raw)
    except Exception as exc:
        logger.error("Agent 1 FAILED: %s", exc)
        raw_opps = []

    if not raw_opps:
        logger.warning("No opportunities from SAM.gov — pipeline will produce empty report")

    # ------------------------------------------------------------------ #
    # Agent 2: Opportunity Analyzer (Claude AI)
    # ------------------------------------------------------------------ #
    _banner("Agent 2/9: Opportunity Analyzer — Claude AI analysis")
    try:
        analyzed_opps = opportunity_analyzer.run(raw_opps or None)
        logger.info("Agent 2 done: %d actionable opportunities", len(analyzed_opps))
    except Exception as exc:
        logger.error("Agent 2 FAILED: %s — using raw data", exc)
        analyzed_opps = raw_opps

    # ------------------------------------------------------------------ #
    # Agent 3: eBay Sourcer
    # ------------------------------------------------------------------ #
    _banner("Agent 3/9: eBay Sourcer — pricing and sourcing")
    try:
        sourced_opps = ebay_sourcer.run(analyzed_opps or None)
        logger.info("Agent 3 done: %d sourced", len(sourced_opps))
    except Exception as exc:
        logger.error("Agent 3 FAILED: %s — no sourcing data", exc)
        sourced_opps = analyzed_opps

    # ------------------------------------------------------------------ #
    # Agent 4: Compliance Checker
    # ------------------------------------------------------------------ #
    _banner("Agent 4/9: Compliance Checker — regulatory review")
    try:
        compliant_opps = compliance_checker.run(sourced_opps or None)
        logger.info("Agent 4 done: %d compliant", len(compliant_opps))
    except Exception as exc:
        logger.error("Agent 4 FAILED: %s", exc)
        compliant_opps = sourced_opps

    # ------------------------------------------------------------------ #
    # Agent 5: Bid Strategist
    # ------------------------------------------------------------------ #
    _banner("Agent 5/9: Bid Strategist — pricing and bid strategy")
    try:
        final_opps = bid_strategist.run(compliant_opps or None)
        logger.info("Agent 5 done: %d opportunities, sorted by priority", len(final_opps))
    except Exception as exc:
        logger.error("Agent 5 FAILED: %s", exc)
        final_opps = compliant_opps

    # ------------------------------------------------------------------ #
    # Agent 6: Incumbent Researcher
    # ------------------------------------------------------------------ #
    _banner("Agent 6/9: Incumbent Researcher — USASpending.gov intel")
    intel_opps = final_opps
    try:
        incumbent_researcher.run_incumbent_research()
        intel_path = Path("data") / "opportunities_with_intel.json"
        if intel_path.exists():
            with open(intel_path, encoding="utf-8") as f:
                intel_opps = json.load(f)
        logger.info("Agent 6 done: %d opportunities with intel", len(intel_opps))
    except Exception as exc:
        logger.error("Agent 6 FAILED: %s", exc)

    # ------------------------------------------------------------------ #
    # Agent 7: Capability Statement Generator
    # ------------------------------------------------------------------ #
    _banner("Agent 7/9: Capability Statement Generator")
    try:
        capability_statement.run_capability_statements()
        logger.info("Agent 7 done: capability statements generated")
    except Exception as exc:
        logger.error("Agent 7 FAILED: %s", exc)

    # ------------------------------------------------------------------ #
    # Agent 8: PDF Report Generator
    # ------------------------------------------------------------------ #
    _banner("Agent 8/9: PDF Report Generator")
    try:
        pdf_path = report_generator.run(intel_opps or None)
        if pdf_path:
            logger.info("Agent 8 done: report at %s", pdf_path)
        else:
            logger.error("Agent 8 produced no output")
    except Exception as exc:
        logger.error("Agent 8 FAILED: %s", exc)

    # ------------------------------------------------------------------ #
    # Agent 9: Bid Draft Generator
    # ------------------------------------------------------------------ #
    _banner("Agent 9/9: Bid Draft Generator — preparing quote drafts")
    try:
        drafts = bid_draft_generator.run()
        logger.info("Agent 9 done: %d bid drafts generated", len(drafts))
    except Exception as exc:
        logger.error("Agent 9 FAILED: %s", exc)
        drafts = []

    # ------------------------------------------------------------------ #
    # Email delivery
    # ------------------------------------------------------------------ #
    _banner("Sending email report")
    display_opps = intel_opps if intel_opps else final_opps
    send_email(pdf_path, display_opps, drafts)

    # ------------------------------------------------------------------ #
    # Tracker summary
    # ------------------------------------------------------------------ #
    try:
        tracker = OpportunityTracker()
        summary = tracker.summary()
        logger.info("Opportunity Tracker totals: %s", summary)
    except Exception:
        pass

    elapsed = time.time() - start
    _banner(f"Pipeline complete in {elapsed:.1f}s — {len(final_opps)} opportunities")
    if pdf_path:
        logger.info("Report: %s", pdf_path.resolve())
    return pdf_path is not None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AMMCO LLC Government Contract Intelligence Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --days 7 --min 2000 --max 25000
  python main.py --schedule daily
        """
    )
    parser.add_argument("--days", type=int, default=3,
                        help="Days back to search SAM.gov (default: 3)")
    parser.add_argument("--min", type=int, default=2_000, dest="min_val",
                        help="Minimum contract value USD (default: 2000)")
    parser.add_argument("--max", type=int, default=25_000, dest="max_val",
                        help="Maximum contract value USD (default: 25000)")
    parser.add_argument("--schedule", choices=["daily", "hourly"], default=None,
                        help="Run on schedule: 'daily' (6am) or 'hourly'")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable debug logging")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    global logger
    logger = _setup_logging(args.verbose)

    if args.schedule == "daily":
        logger.info("Scheduling daily run at 06:00 — press Ctrl+C to stop")
        schedule.every().day.at("06:00").do(
            run_pipeline, days_back=args.days, min_value=args.min_val, max_value=args.max_val
        )
        run_pipeline(days_back=args.days, min_value=args.min_val, max_value=args.max_val)
        while True:
            schedule.run_pending()
            time.sleep(60)

    elif args.schedule == "hourly":
        logger.info("Scheduling hourly run — press Ctrl+C to stop")
        schedule.every().hour.do(
            run_pipeline, days_back=args.days, min_value=args.min_val, max_value=args.max_val
        )
        run_pipeline(days_back=args.days, min_value=args.min_val, max_value=args.max_val)
        while True:
            schedule.run_pending()
            time.sleep(60)

    else:
        success = run_pipeline(days_back=args.days, min_value=args.min_val, max_value=args.max_val)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    logger = logging.getLogger("orchestrator")
    main()
