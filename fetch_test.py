"""Quick targeted fetch using PSC codes for everyday product contracts."""
import json
import os
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
Path("data").mkdir(exist_ok=True)
SAM_API_KEY = os.getenv("SAM_API_KEY", "")

KEYWORDS = [
    "office supplies", "toner", "printer paper", "pens",
    "cleaning supplies", "janitorial", "trash bags", "gloves",
    "batteries", "hand sanitizer", "uniforms", "safety vest",
    "paper towels", "toilet paper", "first aid", "flash drives",
]

# Title-level exclusions — drop anything whose TITLE contains these words.
# Description-level matching causes false positives so we only check the title.
TITLE_EXCLUDE = [
    "construction", "renovation", "remodel", "replace", "repair",
    "aircraft", "missile", "ammunition", "weapon", "explosive", "bomb",
    "software development", "sbir", "solicitation for", "broad agency",
    "mep ", "hvac", "roofing", "plumbing", "concrete", "demolition",
    "access control system", "cable assembly", "valve,", "retainer,",
]

all_opps = []
seen = set()

for kw in KEYWORDS:
    print(f"Searching: {kw}...")
    params = {
        "api_key": SAM_API_KEY,
        "ptype": "o",
        "limit": 10,
        "offset": 0,
        "postedFrom": "01/01/2025",
        "postedTo": "05/12/2025",
        "active": "true",
        "typeOfSetAside": "SBA",
        "q": kw,
    }
    try:
        resp = requests.get(
            "https://api.sam.gov/opportunities/v2/search",
            params=params, timeout=20
        )
        data = resp.json()
        records = data.get("opportunitiesData", [])
        print(f"  {data.get('totalRecords', 0)} total, fetched {len(records)}")
    except Exception as e:
        print(f"  Error: {e}")
        continue

    for r in records:
        uid = r.get("solicitationNumber", "") or r.get("noticeId", "")
        if uid in seen:
            continue
        if uid:
            seen.add(uid)

        # Filter on title only — more precise than full description search
        title_lower = r.get("title", "").lower()
        if any(exc in title_lower for exc in TITLE_EXCLUDE):
            continue

        award = r.get("award") or {}
        val = r.get("estimatedTotalValue") or award.get("amount") or 0
        try:
            val = float(str(val).replace(",", "").replace("$", ""))
        except (ValueError, TypeError):
            val = 0.0

        poc = (r.get("pointOfContact") or [{}])[0]
        place = r.get("placeOfPerformance") or {}
        city = place.get("city", {}).get("name", "")
        state = place.get("state", {}).get("code", "")

        all_opps.append({
            "title": r.get("title", ""),
            "solicitationNumber": r.get("solicitationNumber", ""),
            "agency": r.get("fullParentPathName") or r.get("organizationName", "Unknown"),
            "postedDate": r.get("postedDate", ""),
            "responseDeadLine": r.get("responseDeadLine", ""),
            "description": (r.get("description") or "")[:2000],
            "placeOfPerformance": f"{city}, {state}".strip(", "),
            "pointOfContact": {
                "name": poc.get("fullName", ""),
                "email": poc.get("email", ""),
                "phone": poc.get("phone", ""),
            },
            "estimatedTotalValue": val,
            "typeOfSetAside": r.get("typeOfSetAsideDescription", ""),
            "naicsCode": r.get("naicsCode", ""),
        })

print(f"\n{'='*65}")
print(f"Found {len(all_opps)} product-focused contracts:\n")
for o in all_opps:
    sa = o["typeOfSetAside"][:18]
    print(f"  [{sa:<18}] ${o['estimatedTotalValue']:>8,.0f}  {o['title'][:48]}")

with open("data/raw_opportunities.json", "w", encoding="utf-8") as f:
    json.dump(all_opps, f, indent=2, default=str)

print(f"\nSaved {len(all_opps)} to data/raw_opportunities.json")
