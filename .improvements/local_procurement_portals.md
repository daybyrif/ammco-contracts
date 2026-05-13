# Local Procurement Portals — Agent 1 Expansion

## Status: NOT BUILT — queued for future sprint

## Portals to add as contract sources

| Portal | URL | Notes |
|---|---|---|
| NYS Contract Reporter | https://www.nyscontractreporter.com | NY State agencies, authorities, school districts |
| NYC PASSPort | https://passport.cityofnewyork.us | NYC agency procurement |
| NYC Procurement Portal | https://procurement.cityofnewyork.us | Broader NYC bids |
| Nassau County | https://www.nassaucountyny.gov/purchasing | County-level bids |
| Suffolk County | https://www.suffolkcountyny.gov/purchasing | County-level bids |
| Empire State Development | https://esd.ny.gov/doing-business | NY State development projects |

## Why this matters

- Smaller contracts ($1k-$25k) more appropriate for AMMCO's current scale
- Less federal compliance overhead (no FAR, no Buy American Act, no ITAR)
- Geographic proximity — NY-based vendors preferred for local contracts
- Less competition than federal SAM.gov contracts
- Faster award and payment cycles than federal (often Net 15 vs Net 30)

## Implementation plan

- Build `agents/local_scout.py` parallel to `contract_scout.py`
- Scrape or API-connect to each portal
- Normalize to same schema as `raw_opportunities.json`
- Merge results with SAM.gov results before opportunity_analyzer runs
- Add `source_portal` field to track origin

## Priority order to build
1. NYS Contract Reporter (largest volume)
2. NYC PASSPort (most structured API)
3. Nassau County (close to AMMCO location in Queens)
4. Suffolk County
