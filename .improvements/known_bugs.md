# Known Bugs & Fixes Needed

## 1. Claude JSON truncation in opportunity_analyzer.py
**Status:** Active bug
**Symptom:** "Claude returned invalid JSON: Unterminated string" for ~30% of opportunities
**Cause:** `max_tokens=1024` is too low — Claude's JSON response gets cut off mid-string on detailed contracts
**Fix:** Increase `max_tokens` from 1024 to 2048 in `_analyze_with_claude()` in `agents/opportunity_analyzer.py`

## 2. Arrow character encoding error in incumbent_researcher.py
**Status:** Active bug  
**Symptom:** `'charmap' codec can't encode character '→'` when saving expiring contracts
**Cause:** Print statement uses → arrow character which Windows console can't encode
**Fix:** Change `print(f"  Found {len(expiring)} expiring contracts → {exp_path}")` 
to `print(f"  Found {len(expiring)} expiring contracts -> {exp_path}")` in `run_incumbent_research()`

## 3. datetime.utcnow() deprecation warnings
**Status:** Warning only (not breaking)
**Symptom:** DeprecationWarning on Python 3.13 across multiple agents
**Cause:** Python 3.13 deprecates `datetime.utcnow()` in favor of `datetime.now(datetime.UTC)`
**Fix:** Replace all `datetime.utcnow()` calls across agents/ with `datetime.now(datetime.UTC)`

## 4. eBay Production API returning 500 errors
**Status:** Temporary — resolves itself
**Symptom:** All eBay API calls return 500 Server Error
**Cause:** New production keys need 24-48 hours to fully activate after approval
**Fix:** None needed — wait 24-48 hours and retry. Falls back to scraping in the meantime.
