# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Workflow Orchestration

### 1. Plan Mode Default
- Enter plan mode for ANY non-trivial task (3+ steps or architectural decisions)
- If something goes sideways, STOP and re-plan immediately - don't keep pushing
- Use plan mode for verification steps, not just building
- Write detailed specs upfront to reduce ambiguity

### 2. Subagent Strategy to keep main context window clean
- Offload research, exploration, and parallel analysis to subagents
- For complex problems, throw more compute at it via subagents
- One task per subagent for focused execution

### 3. Self-Improvement Loop
- After ANY correction from the user: update tasks/lessons.md with the pattern
- Write rules for yourself that prevent the same mistake
- Ruthlessly iterate on these lessons until mistake rate drops
- Review lessons at session start for relevant project

### 4. Verification Before Done
- Never mark a task complete without proving it works
- Diff behavior between main and your changes when relevant
- Ask yourself: "Would a staff engineer approve this?"
- Run tests, check logs, demonstrate correctness

### 5. Demand Elegance (Balanced)
- For non-trivial changes: pause and ask "is there a more elegant way?"
- If a fix feels hacky: "Knowing everything I know now, implement the elegant solution"
- Skip this for simple, obvious fixes - don't over-engineer
- Challenge your own work before presenting it

### 6. Autonomous Bug Fixing
- When given a bug report: just fix it. Don't ask for hand-holding
- Point at logs, errors, failing tests -> then resolve them
- Zero context switching required from the user
- Go fix failing CI tests without being told how

## Task Management

- **Plan First**: Write plan to tasks/todo.md with checkable items
- **Verify Plan**: Check in before starting implementation
- **Track Progress**: Mark items complete as you go
- **Explain Changes**: High-level summary at each step
- **Document Results**: Add review to tasks/todo.md
- **Capture Lessons**: Update tasks/lessons.md after corrections

## Core Principles

- **Simplicity First**: Make every change as simple as possible. Impact minimal code.
- **No Laziness**: Find root causes. No temporary fixes. Senior developer standards.
- **Minimal Impact**: Changes should only touch what's necessary. Avoid introducing bugs.

## Project Architecture

This is a **multi-agent pipeline** for government contract sourcing:

```
main.py (Orchestrator)
  └── agents/contract_scout.py       → SAM.gov API → data/raw_opportunities.json
  └── agents/opportunity_analyzer.py → Claude API  → data/analyzed_opportunities.json
  └── agents/ebay_sourcer.py         → eBay search → data/sourced_opportunities.json
  └── agents/compliance_checker.py   → Rule check  → data/compliant_opportunities.json
  └── agents/bid_strategist.py       → Bid logic   → data/final_opportunities.json
  └── agents/report_generator.py     → reportlab   → reports/AMMCO_Contracts_YYYY-MM-DD.pdf
```

## Key Design Decisions

- **Never crash the full pipeline** for one bad record — wrap per-record logic in try/except
- **Fallback chain**: eBay API → eBay scraping → Amazon/Google Shopping URLs for manual lookup
- **Fallback chain**: Claude API → template-based analysis if API fails
- All secrets come from `.env` only — never hardcode
- `data/`, `reports/`, `logs/` auto-created on first run

## Agent Contracts (Data Schemas)

Each agent reads its input and writes its output as JSON arrays.

### raw_opportunities.json fields
`title, solicitationNumber, agency, postedDate, responseDeadLine, description,
placeOfPerformance, pointOfContact, estimatedTotalValue, typeOfSetAside, contractType`

### analyzed_opportunities.json adds
`plain_english_summary, items_needed, sourceable, ebay_search_terms,
estimated_unit_cost, compliance_flags, contract_type, difficulty_score,
recommended_bid_price, estimated_profit_margin`

### sourced_opportunities.json adds
`ebay_results (top 3), lowest_source_cost, highest_source_cost,
recommended_source, estimated_profit, roi_percentage, fulfillment_risk`

### compliant_opportunities.json adds
`compliance_level (GREEN/YELLOW/RED), compliance_notes`

### final_opportunities.json adds
`how_to_bid, bid_deadline, bid_price_recommendation, payment_terms,
estimated_payment_date, total_potential_revenue, total_estimated_profit,
recurring_annual_value, priority_score`

## Running the Pipeline

```bash
# Install dependencies
pip install -r requirements.txt

# Single run (default: 3 days back, $2k-$5k)
python main.py

# Custom parameters
python main.py --days 3 --min 2000 --max 5000

# Scheduled daily run at 6am
python main.py --schedule daily
```

## Environment Variables

See `.env.example` for all required variables. Copy to `.env` and fill in values.
Critical: `SAM_API_KEY`, `ANTHROPIC_API_KEY`. Optional: `EBAY_APP_ID` (falls back to scraping).
