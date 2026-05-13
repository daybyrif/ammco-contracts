"""
Populates data/raw_opportunities.json with realistic small-purchase
product contracts for pipeline testing. No API calls needed.
"""
import json
from pathlib import Path

Path("data").mkdir(exist_ok=True)

opportunities = [
    {
        "title": "Office Supplies - Pens, Paper, Folders, Tape, Staples",
        "solicitationNumber": "TEST-2025-001",
        "agency": "Department of Veterans Affairs - VA New York Harbor",
        "postedDate": "2026-05-01",
        "responseDeadLine": "2026-06-06T17:00:00",
        "description": (
            "The Department of Veterans Affairs requires a one-time purchase of general office supplies "
            "for the New York Harbor Healthcare System administrative offices. Items include: "
            "100 boxes ballpoint pens (blue/black), 20 cases copy paper (8.5x11, 500 sheets/ream, 10 reams/case), "
            "200 manila folders (letter size), 50 rolls scotch tape with dispensers, "
            "30 boxes staples (standard), 20 staplers, 50 boxes paper clips, "
            "30 boxes binder clips (assorted sizes). All items must be delivered to "
            "800 Poly Place, Brooklyn, NY 11209 within 14 days of award. "
            "This is a Total Small Business Set-Aside."
        ),
        "placeOfPerformance": "Brooklyn, NY",
        "pointOfContact": {
            "name": "James Whitfield",
            "email": "james.whitfield@va.gov",
            "phone": "718-555-0142",
        },
        "estimatedTotalValue": 3200.00,
        "typeOfSetAside": "Total Small Business Set-Aside",
        "naicsCode": "424120",
    },
    {
        "title": "Janitorial Supplies - Trash Bags, Paper Towels, Hand Soap, Disinfectant",
        "solicitationNumber": "TEST-2025-002",
        "agency": "General Services Administration - Federal Building NY",
        "postedDate": "2026-05-03",
        "responseDeadLine": "2026-06-02T17:00:00",
        "description": (
            "GSA requires janitorial and cleaning supplies for the Jacob K. Javits Federal Building "
            "in New York City. One-time purchase. Required items: "
            "4 cases heavy duty contractor trash bags (42 gallon, 50/case), "
            "10 cases paper towels (multifold, 250 sheets, 16 packs/case), "
            "6 cases liquid hand soap (1 gallon jugs, 4/case), "
            "4 cases disinfectant spray (12 cans/case), "
            "2 cases nitrile gloves (large, 100/box, 10 boxes/case), "
            "3 cases toilet paper (2-ply, 500 sheets, 96 rolls/case), "
            "10 microfiber mop heads, 5 mop handles. "
            "Delivery to 26 Federal Plaza, New York, NY 10278. FOB Destination. "
            "Small Business Set-Aside under simplified acquisition procedures."
        ),
        "placeOfPerformance": "New York, NY",
        "pointOfContact": {
            "name": "Patricia Monroe",
            "email": "patricia.monroe@gsa.gov",
            "phone": "212-555-0198",
        },
        "estimatedTotalValue": 2800.00,
        "typeOfSetAside": "Total Small Business Set-Aside",
        "naicsCode": "423990",
    },
    {
        "title": "Safety Vests and Hard Hats - High Visibility PPE",
        "solicitationNumber": "TEST-2025-003",
        "agency": "U.S. Army Corps of Engineers - New York District",
        "postedDate": "2026-05-05",
        "responseDeadLine": "2026-05-29T14:00:00",
        "description": (
            "The U.S. Army Corps of Engineers New York District requires personal protective equipment "
            "for site inspection personnel. Items required: "
            "50 high-visibility safety vests (ANSI Class 2, assorted sizes S/M/L/XL/2XL), "
            "30 hard hats (white, ANSI Type I Class E, with ratchet suspension), "
            "30 pairs safety glasses (clear lens, ANSI Z87.1 compliant), "
            "25 pairs work gloves (leather palm, assorted sizes). "
            "All items must meet ANSI/ISEA standards. Delivery to "
            "26 Federal Plaza Room 2109, New York NY 10278 within 10 business days. "
            "Total Small Business Set-Aside. Simplified Acquisition."
        ),
        "placeOfPerformance": "New York, NY",
        "pointOfContact": {
            "name": "Robert Chen",
            "email": "robert.chen@usace.army.mil",
            "phone": "917-555-0231",
        },
        "estimatedTotalValue": 4100.00,
        "typeOfSetAside": "Total Small Business Set-Aside",
        "naicsCode": "423450",
    },
    {
        "title": "Toner Cartridges and Printer Supplies - HP and Canon Compatible",
        "solicitationNumber": "TEST-2025-004",
        "agency": "Social Security Administration - Queens District Office",
        "postedDate": "2026-05-06",
        "responseDeadLine": "2026-06-04T17:00:00",
        "description": (
            "The Social Security Administration Queens District Office requires printer consumables. "
            "Items needed: "
            "20 HP 26A Black Toner Cartridges (CF226A) for HP LaserJet Pro M402, "
            "10 HP 414A Black Toner (W2020A) for HP Color LaserJet Pro M454, "
            "10 HP 414A Cyan Toner (W2021A), "
            "10 HP 414A Magenta Toner (W2022A), "
            "10 HP 414A Yellow Toner (W2023A), "
            "15 Canon 046 Black Toner for Canon imageCLASS MF733Cdw, "
            "10 reams premium laser paper (24lb, 8.5x11). "
            "OEM or high-quality compatible cartridges acceptable. "
            "Delivery to 1 Jamaica Center, Jamaica NY 11435. "
            "Small Business Set-Aside."
        ),
        "placeOfPerformance": "Jamaica, NY",
        "pointOfContact": {
            "name": "Linda Torres",
            "email": "linda.torres@ssa.gov",
            "phone": "718-555-0367",
        },
        "estimatedTotalValue": 2400.00,
        "typeOfSetAside": "Total Small Business Set-Aside",
        "naicsCode": "423420",
    },
    {
        "title": "Staff Uniforms - Polo Shirts and Pants for Facilities Team",
        "solicitationNumber": "TEST-2025-005",
        "agency": "Department of Homeland Security - FEMA Region 2",
        "postedDate": "2026-05-07",
        "responseDeadLine": "2026-06-12T17:00:00",
        "description": (
            "FEMA Region 2 requires uniform shirts and pants for the facilities maintenance team. "
            "Items required: "
            "40 polo shirts (navy blue, embroidered FEMA logo, sizes S through 3XL), "
            "40 cargo pants (khaki, sizes 30x30 through 40x34), "
            "20 fleece jackets (navy blue, zip-up, embroidered logo, sizes S-3XL). "
            "Embroidery specs: FEMA logo left chest, team name on back. "
            "Fabric: minimum 60% cotton polo shirts, durable work pants. "
            "Delivery to 26 Federal Plaza 17th Floor, New York NY 10278 within 21 days of award. "
            "Small Disadvantaged Business Set-Aside."
        ),
        "placeOfPerformance": "New York, NY",
        "pointOfContact": {
            "name": "Angela Davis",
            "email": "angela.davis@fema.dhs.gov",
            "phone": "212-555-0412",
        },
        "estimatedTotalValue": 4800.00,
        "typeOfSetAside": "Small Disadvantaged Business",
        "naicsCode": "448190",
    },
]

out = Path("data/raw_opportunities.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(opportunities, f, indent=2)

print(f"Wrote {len(opportunities)} test opportunities to {out}\n")
for o in opportunities:
    print(f"  ${o['estimatedTotalValue']:>6,.0f}  [{o['typeOfSetAside'][:25]}]  {o['title'][:55]}")
