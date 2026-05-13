# Lessons Learned

Rules derived from corrections, near-misses, and validated patterns.
Updated after each significant session.

---

## Pipeline Robustness

**Never let one record crash the pipeline.**
- **Why:** Government API data is inconsistent — missing fields, wrong types, null where strings expected.
- **How to apply:** Every per-record loop must be wrapped in `try/except`. Log the error and `continue`.

**Always provide a fallback chain.**
- **Why:** eBay scraping gets blocked, Claude API has rate limits, SAM.gov goes down.
- **How to apply:** eBay API → web scraping → manual search URLs. Claude API → template analysis. Never return None silently.

---

## Data Handling

**Coerce all numeric fields explicitly.**
- **Why:** SAM.gov returns estimated values as strings, with commas, dollar signs, or None.
- **How to apply:** Use `float(str(val).replace(",", "").replace("$", ""))` with a try/except around it.

**Deduplicate by solicitationNumber before processing.**
- **Why:** Keyword searches and NAICS searches overlap — same contract appears multiple times.
- **How to apply:** Use a `seen_ids: set[str]` in the scout agent.

---

## Claude API Usage

**Strip markdown fences from Claude's JSON response.**
- **Why:** Claude sometimes wraps JSON in ```json ... ``` even when told not to.
- **How to apply:** Check if response starts with ``` and strip the first/last lines.

**Use `claude-sonnet-4-6` as the model ID.**
- **Why:** `claude-sonnet-4-20250514` is an older format — current SDK uses short IDs.
- **How to apply:** Always reference the system context for current model IDs.

---

## eBay Scraping

**Parse price ranges by taking the lower bound.**
- **Why:** eBay shows "$X to $Y" for listings with variants. We want the optimistic source cost.
- **How to apply:** `re.search(r"\$?([\d,]+\.?\d*)", price_text)` — first match is the lower bound.

**Add `time.sleep(1.0)` between eBay requests.**
- **Why:** Rapid scraping triggers bot detection and results in 429s or CAPTCHAs.
- **How to apply:** Sleep after each search term in the sourcer loop.

---

## PDF Generation

**Use `KeepTogether` for multi-row content blocks.**
- **Why:** reportlab can split a table awkwardly across pages, breaking the visual layout.
- **How to apply:** Wrap `[table, spacer, next_table]` in `KeepTogether([...])` when needed.

**Test with empty/short opportunity lists.**
- **Why:** Executive summary KPI math divides by zero on empty input.
- **How to apply:** Guard all division with `if denominator > 0` checks.
