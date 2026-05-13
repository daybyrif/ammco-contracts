"""
AMMCO LLC Government Contract Intelligence — Orchestrator
Runs all agents in sequence and emails the resulting PDF report.

Usage:
  python main.py                          # single run, default params
  python main.py --days 3 --min 2000 --max 5000
  python main.py --schedule daily         # run at 06:00 every day
"""

import argparse
import json
import logging
import os
import smtplib
import sys
import time
from datetime import datetime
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
for _d in ("data", "reports", "logs", "tasks"):
    Path(_d).mkdir(parents=True, exist_ok=True)

from agents import (  # noqa: E402 — dirs must exist first
    bid_strategist,
    capability_statement,
    compliance_checker,
    contract_scout,
    ebay_sourcer,
    incumbent_researcher,
    opportunity_analyzer,
    report_generator,
)

EMAIL_TO = os.getenv("EMAIL_TO", "ammco.nyc@gmail.com")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

LOG_FILE = Path("logs") / "pipeline.log"


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _setup_logging(verbose: bool = False) -> logging.Logger:
    level = logging.DEBUG if verbose else logging.INFO

    handler = colorlog.StreamHandler()
    handler.setFormatter(colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s [%(levelname)s]%(reset)s %(message)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG": "cyan",
            "INFO": "green",
            "WARNING": "yellow",
            "ERROR": "red",
            "CRITICAL": "bold_red",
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
# Email delivery
# ---------------------------------------------------------------------------

def send_email(pdf_path: Path, opportunity_count: int) -> bool:
    if not SMTP_USER or not SMTP_PASS:
        logger.warning("SMTP credentials not configured — skipping email delivery")
        logger.info("To enable email: set SMTP_USER, SMTP_PASS, SMTP_HOST in .env")
        return False

    today = datetime.utcnow().strftime("%B %d, %Y")
    subject = f"AMMCO Contract Report — {today} ({opportunity_count} opportunities)"

    body = f"""Hello AMMCO Team,

Your daily government contract intelligence report is attached.

Summary:
• Date: {today}
• Opportunities found: {opportunity_count}
• Report file: {pdf_path.name}

Please review the PDF and use the action checklist on the final page to make bid/pass decisions.

Best regards,
AMMCO Contract Intelligence System
"""

    msg = MIMEMultipart()
    msg["From"] = SMTP_USER
    msg["To"] = EMAIL_TO
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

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

def _banner(msg: str):
    width = 60
    logger.info("=" * width)
    logger.info("  %s", msg)
    logger.info("=" * width)


def run_pipeline(days_back: int = 3, min_value: int = 2000, max_value: int = 5000) -> bool:
    start = time.time()
    _banner(f"AMMCO Contract Pipeline  —  {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")

    pdf_path = None
    final_opps = []

    # ------------------------------------------------------------------ #
    # Agent 1: Contract Scout
    # ------------------------------------------------------------------ #
    _banner("Agent 1/6: Contract Scout — fetching SAM.gov opportunities")
    try:
        raw_opps = contract_scout.run(days_back=days_back, min_value=min_value, max_value=max_value)
        logger.info("Agent 1 complete: %d raw opportunities", len(raw_opps))
    except Exception as exc:
        logger.error("Agent 1 FAILED: %s — continuing with empty list", exc)
        raw_opps = []

    if not raw_opps:
        logger.warning("No opportunities found from SAM.gov — pipeline will produce empty report")

    # ------------------------------------------------------------------ #
    # Agent 2: Opportunity Analyzer
    # ------------------------------------------------------------------ #
    _banner("Agent 2/6: Opportunity Analyzer — Claude AI analysis")
    try:
        analyzed_opps = opportunity_analyzer.run(raw_opps if raw_opps else None)
        logger.info("Agent 2 complete: %d actionable opportunities", len(analyzed_opps))
    except Exception as exc:
        logger.error("Agent 2 FAILED: %s — continuing with raw data", exc)
        analyzed_opps = raw_opps  # best-effort fallback

    # ------------------------------------------------------------------ #
    # Agent 3: eBay Sourcer
    # ------------------------------------------------------------------ #
    _banner("Agent 3/6: eBay Sourcer — pricing and sourcing research")
    try:
        sourced_opps = ebay_sourcer.run(analyzed_opps if analyzed_opps else None)
        logger.info("Agent 3 complete: %d sourced opportunities", len(sourced_opps))
    except Exception as exc:
        logger.error("Agent 3 FAILED: %s — continuing without sourcing data", exc)
        sourced_opps = analyzed_opps

    # ------------------------------------------------------------------ #
    # Agent 4: Compliance Checker
    # ------------------------------------------------------------------ #
    _banner("Agent 4/6: Compliance Checker — regulatory review")
    try:
        compliant_opps = compliance_checker.run(sourced_opps if sourced_opps else None)
        logger.info("Agent 4 complete: %d compliant opportunities", len(compliant_opps))
    except Exception as exc:
        logger.error("Agent 4 FAILED: %s — continuing without compliance data", exc)
        compliant_opps = sourced_opps

    # ------------------------------------------------------------------ #
    # Agent 5: Bid Strategist
    # ------------------------------------------------------------------ #
    _banner("Agent 5/6: Bid Strategist — pricing and strategy")
    try:
        final_opps = bid_strategist.run(compliant_opps if compliant_opps else None)
        logger.info("Agent 5 complete: %d final opportunities, sorted by priority", len(final_opps))
    except Exception as exc:
        logger.error("Agent 5 FAILED: %s — continuing with unsorted data", exc)
        final_opps = compliant_opps

    # ------------------------------------------------------------------ #
    # Agent 9: Incumbent Researcher
    # ------------------------------------------------------------------ #
    _banner("Agent 6/8: Incumbent Researcher — USASpending.gov competitive intel")
    intel_opps = final_opps
    try:
        incumbent_researcher.run_incumbent_research()
        # Load enriched data written by the agent
        _intel_path = Path("data") / "opportunities_with_intel.json"
        if _intel_path.exists():
            with open(_intel_path, encoding="utf-8") as _f:
                intel_opps = json.load(_f)
        logger.info("Agent 9 complete: %d opportunities enriched with incumbent intel", len(intel_opps))
    except Exception as exc:
        logger.error("Agent 9 FAILED: %s — continuing without incumbent intel", exc)

    # ------------------------------------------------------------------ #
    # Agent 8: Capability Statement Generator
    # ------------------------------------------------------------------ #
    _banner("Agent 7/8: Capability Statement Generator — building tailored PDFs")
    try:
        capability_statement.run_capability_statements()
        logger.info("Agent 8 complete: capability statements generated")
    except Exception as exc:
        logger.error("Agent 8 FAILED: %s — continuing without capability statements", exc)

    # ------------------------------------------------------------------ #
    # Agent 6: PDF Report Generator
    # ------------------------------------------------------------------ #
    _banner("Agent 8/8: PDF Report Generator — building report")
    try:
        pdf_path = report_generator.run(intel_opps if intel_opps else None)
        if pdf_path:
            logger.info("Agent 6 complete: report at %s", pdf_path)
        else:
            logger.error("Agent 6 produced no output")
    except Exception as exc:
        logger.error("Agent 6 FAILED: %s", exc)

    # ------------------------------------------------------------------ #
    # Email delivery
    # ------------------------------------------------------------------ #
    if pdf_path and pdf_path.exists():
        _banner("Sending email report")
        send_email(pdf_path, len(final_opps))
    else:
        logger.warning("No PDF to email")

    elapsed = time.time() - start
    _banner(f"Pipeline complete in {elapsed:.1f}s — {len(final_opps)} opportunities in report")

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
  python main.py --days 3 --min 2000 --max 5000
  python main.py --schedule daily
        """
    )
    parser.add_argument("--days", type=int, default=3,
                        help="How many days back to search SAM.gov (default: 3)")
    parser.add_argument("--min", type=int, default=2000, dest="min_val",
                        help="Minimum contract value in USD (default: 2000)")
    parser.add_argument("--max", type=int, default=5000, dest="max_val",
                        help="Maximum contract value in USD (default: 5000)")
    parser.add_argument("--schedule", choices=["daily", "hourly"], default=None,
                        help="Run on a schedule: 'daily' (6am) or 'hourly'")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable debug logging")
    return parser.parse_args()


def main():
    args = _parse_args()

    global logger
    logger = _setup_logging(args.verbose)

    if args.schedule == "daily":
        logger.info("Scheduling daily run at 06:00 — press Ctrl+C to stop")
        schedule.every().day.at("06:00").do(
            run_pipeline,
            days_back=args.days,
            min_value=args.min_val,
            max_value=args.max_val,
        )
        # Run once immediately on startup
        run_pipeline(days_back=args.days, min_value=args.min_val, max_value=args.max_val)
        while True:
            schedule.run_pending()
            time.sleep(60)

    elif args.schedule == "hourly":
        logger.info("Scheduling hourly run — press Ctrl+C to stop")
        schedule.every().hour.do(
            run_pipeline,
            days_back=args.days,
            min_value=args.min_val,
            max_value=args.max_val,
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
