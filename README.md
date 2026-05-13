# AMMCO LLC — Government Contract Intelligence System

Automated multi-agent pipeline that finds, analyzes, prices, and reports on small government contracts from SAM.gov — optimized for resellers sourcing on eBay.

---

## How It Works

```
SAM.gov API → Claude AI Analysis → eBay Sourcing → Compliance Check → Bid Strategy → PDF Report → Email
```

| Agent | File | Input | Output |
|-------|------|-------|--------|
| 1. Contract Scout | `agents/contract_scout.py` | SAM.gov API | `data/raw_opportunities.json` |
| 2. Opportunity Analyzer | `agents/opportunity_analyzer.py` | Raw opportunities | `data/analyzed_opportunities.json` |
| 3. eBay Sourcer | `agents/ebay_sourcer.py` | Analyzed opps | `data/sourced_opportunities.json` |
| 4. Compliance Checker | `agents/compliance_checker.py` | Sourced opps | `data/compliant_opportunities.json` |
| 5. Bid Strategist | `agents/bid_strategist.py` | Compliant opps | `data/final_opportunities.json` |
| 6. Report Generator | `agents/report_generator.py` | Final opps | `reports/AMMCO_Contracts_YYYY-MM-DD.pdf` |
| 7. Incumbent Researcher | `agents/incumbent_researcher.py` | Final opps | `data/opportunities_with_intel.json` |
| 8. Capability Statement | `agents/capability_statement.py` | Enriched opps | `reports/capability_statements/*.pdf` |

---

## Setup

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure your environment

```bash
cp .env.example .env
```

Then edit `.env` and fill in your API keys:

```env
SAM_API_KEY=SAM-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
ANTHROPIC_API_KEY=sk-ant-api03-...
EBAY_APP_ID=PENDING          # or your real eBay App ID
EMAIL_TO=ammco.nyc@gmail.com
```

### 3. Get API Keys

**SAM.gov API Key** (required)
1. Go to https://sam.gov/profile/Details
2. Sign in or create a free account
3. Under "User Details" → click "Get API Key"
4. Copy the key into `SAM_API_KEY` in your `.env`

**Anthropic API Key** (required for AI analysis)
1. Go to https://console.anthropic.com
2. Sign in → API Keys → Create Key
3. Copy into `ANTHROPIC_API_KEY` in your `.env`

**eBay App ID** (optional — falls back to web scraping)
1. Go to https://developer.ebay.com
2. Create a developer account (free)
3. My eBay → Developer → Keys → Create App ID
4. Copy the Production App ID into `EBAY_APP_ID` in your `.env`
5. If left as `PENDING`, the system will scrape eBay search results instead

**Gmail App Password** (optional — for email delivery)
1. Go to your Google Account → Security → 2-Step Verification (must be enabled)
2. At bottom → App Passwords → Generate
3. Select "Mail" and "Windows Computer"
4. Copy the 16-character password into `SMTP_PASS`
5. Set `SMTP_USER` to your Gmail address

---

## Running the Pipeline

### Single run (default: 3 days back, $2,000–$5,000 contracts)
```bash
python main.py
```

### Custom parameters
```bash
python main.py --days 3 --min 2000 --max 5000
```

### Daily scheduled run at 6:00 AM
```bash
python main.py --schedule daily
```

### Hourly run
```bash
python main.py --schedule hourly
```

### Debug / verbose output
```bash
python main.py --verbose
```

---

## Cron Job (Linux/Mac)

To run automatically at 6 AM every day:

```bash
crontab -e
```

Add this line (adjust the path):
```
0 6 * * * cd /path/to/ammco-contracts && /usr/bin/python3 main.py >> logs/cron.log 2>&1
```

### Windows Task Scheduler

1. Open Task Scheduler → Create Basic Task
2. Name: "AMMCO Daily Contracts"
3. Trigger: Daily at 6:00 AM
4. Action: Start a program
5. Program: `python`
6. Arguments: `C:\path\to\ammco-contracts\main.py`
7. Start in: `C:\path\to\ammco-contracts`

---

## Reading the PDF Report

The PDF has three sections:

**Page 1 — Executive Summary**
- Total opportunities found, total revenue potential, estimated profit
- Top 3 highest-priority picks with one-line summaries
- Compliance color-coded summary (GREEN / YELLOW)

**One page per opportunity**
- Plain-English summary of what the contract requires
- Items table showing exactly what to source
- eBay sourcing box with top listings and prices
- Financials: bid price, profit margin, ROI, estimated payment date
- Compliance status with specific notes
- Step-by-step bid submission instructions
- Deadline in large red text
- Point of contact (name, email, phone)

**Final page — Action Checklist**
- All opportunities listed with Bid / Pass / Research More checkboxes
- Print this page and use it in your team review meeting

---

## Contract Filters

The system finds contracts matching:

**NAICS Codes:**
- 423420 — Office Equipment Merchant Wholesalers
- 423620 — Electrical Appliance Merchant Wholesalers
- 423990 — Other Durable Goods Merchant Wholesalers
- 424120 — Stationery and Office Supplies Merchant Wholesalers
- 424210 — Drugs and Druggists' Sundries Merchant Wholesalers
- 448190 — Other Clothing Stores
- 451110 — Sporting Goods Stores
- 452319 — All Other General Merchandise Stores
- 493110 — General Warehousing and Storage
- 541614 — Process, Physical Distribution, and Logistics Consulting

**Keyword searches:** office supplies, electronics, clothing, sporting goods, furniture, tools, cleaning supplies, safety equipment, medical supplies, janitorial

---

## Compliance Colors

| Color | Meaning | Action |
|-------|---------|--------|
| 🟢 GREEN | No issues identified | Safe to bid |
| 🟡 YELLOW | Needs review | Check before bidding |
| 🔴 RED | Do not bid | Auto-removed from pipeline |

RED items are automatically removed for: ITAR defense items, weapons, classified materials.

YELLOW items need manual review for: Buy American Act, Berry Amendment (textiles), AbilityOne, FDA-regulated items.

---

## File Structure

```
ammco-contracts/
├── main.py                        # Orchestrator — run this
├── agents/
│   ├── contract_scout.py          # Agent 1: SAM.gov API
│   ├── opportunity_analyzer.py    # Agent 2: Claude AI analysis
│   ├── ebay_sourcer.py            # Agent 3: eBay pricing
│   ├── compliance_checker.py      # Agent 4: Regulatory check
│   ├── bid_strategist.py          # Agent 5: Bid strategy
│   ├── report_generator.py        # Agent 6: PDF output
│   ├── incumbent_researcher.py    # Agent 7: USASpending.gov intel
│   └── capability_statement.py    # Agent 8: PDF capability statements
├── data/                          # JSON data between agents (auto-created)
├── reports/                       # PDF reports output (auto-created)
├── logs/                          # Pipeline logs (auto-created)
├── tasks/                         # Development task tracking
├── .env                           # Your API keys (DO NOT COMMIT)
├── .env.example                   # Template for .env
├── requirements.txt
├── CLAUDE.md                      # AI assistant guidance
└── README.md
```

---

## Troubleshooting

**"No opportunities found"**
- Check your SAM.gov API key is valid and not expired
- Try increasing `--days` (e.g., `--days 7`)
- Verify your SAM.gov account is active at https://sam.gov

**"Claude API error"**
- Check your Anthropic API key and account credits
- The system will fall back to template-based analysis automatically

**"eBay scraping blocked"**
- eBay occasionally blocks scrapers; the report will show manual search URLs instead
- Get a free eBay App ID to use the official API (more reliable)

**Email not sending**
- Ensure `SMTP_USER` and `SMTP_PASS` are set in `.env`
- For Gmail: use an App Password, not your account password
- Check your firewall allows outbound port 587

**Report has no items**
- Check `logs/pipeline.log` for errors from each agent
- Run `python main.py --verbose` for detailed output
- Check `data/` folder — each agent saves intermediate JSON you can inspect

---

## Support

Contact: ammco.nyc@gmail.com
