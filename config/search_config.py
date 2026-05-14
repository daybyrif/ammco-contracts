"""
Search configuration for the AMMCO contract scout.
All product categories, scoring weights, filter rules, and thresholds live here.
Edit this file to tune what the agent searches for and how it scores results.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Product categories with SAM.gov search synonyms
# Each entry: primary keyword + procurement-style synonyms + sourcing flag
# ---------------------------------------------------------------------------

PRODUCT_CATEGORIES: dict[str, dict] = {
    "office_chair": {
        "primary": "office chair",
        "synonyms": ["ergonomic chair", "task chair", "office seating"],
        "easy_to_source": True,
    },
    "wireless_keyboard": {
        "primary": "wireless keyboard",
        "synonyms": ["bluetooth keyboard", "cordless keyboard", "USB keyboard"],
        "easy_to_source": True,
    },
    "webcam": {
        "primary": "webcam",
        "synonyms": ["USB camera", "video conferencing camera", "video conferencing equipment"],
        "easy_to_source": True,
    },
    "docking_station": {
        "primary": "docking station",
        "synonyms": ["laptop dock", "USB-C dock", "port replicator"],
        "easy_to_source": True,
    },
    "monitor_stand": {
        "primary": "monitor stand",
        "synonyms": ["monitor arm", "display stand", "desk mount monitor"],
        "easy_to_source": True,
    },
    "hdmi_cable": {
        "primary": "HDMI cable",
        "synonyms": ["display cable", "video cable", "monitor cable"],
        "easy_to_source": True,
    },
    "printer": {
        "primary": "printer",
        "synonyms": ["laser printer", "inkjet printer", "office printer", "desktop printer"],
        "easy_to_source": True,
    },
    "thermal_printer": {
        "primary": "thermal printer",
        "synonyms": ["label printer", "receipt printer", "barcode label printer"],
        "easy_to_source": True,
    },
    "barcode_scanner": {
        "primary": "barcode scanner",
        "synonyms": ["handheld scanner", "barcode reader", "QR code scanner"],
        "easy_to_source": True,
    },
    "air_purifier": {
        "primary": "air purifier",
        "synonyms": ["HEPA purifier", "air filtration unit", "air cleaner"],
        "easy_to_source": True,
    },
    "mini_refrigerator": {
        "primary": "mini refrigerator",
        "synonyms": ["compact refrigerator", "mini fridge", "undercounter refrigerator"],
        "easy_to_source": True,
    },
    "whiteboard": {
        "primary": "whiteboard",
        "synonyms": ["dry erase board", "dry-erase board", "marker board"],
        "easy_to_source": True,
    },
    "filing_cabinet": {
        "primary": "filing cabinet",
        "synonyms": ["file cabinet", "lateral file", "vertical file cabinet"],
        "easy_to_source": True,
    },
    "storage_bins": {
        "primary": "storage bins",
        "synonyms": ["plastic storage containers", "storage totes", "storage boxes"],
        "easy_to_source": True,
    },
    "paper_shredder": {
        "primary": "paper shredder",
        "synonyms": ["document shredder", "cross-cut shredder", "micro-cut shredder"],
        "easy_to_source": True,
    },
    "vacuum_cleaner": {
        "primary": "vacuum cleaner",
        "synonyms": ["commercial vacuum", "upright vacuum", "canister vacuum"],
        "easy_to_source": True,
    },
    "paper_towels": {
        "primary": "paper towels",
        "synonyms": ["paper towel rolls", "paper towel case", "hand towels"],
        "easy_to_source": True,
    },
    "hand_sanitizer": {
        "primary": "hand sanitizer",
        "synonyms": ["hand sanitizer gel", "alcohol-based sanitizer", "hand hygiene dispenser"],
        "easy_to_source": True,
    },
    "nitrile_gloves": {
        "primary": "nitrile gloves",
        "synonyms": ["exam gloves", "disposable gloves", "latex-free gloves"],
        "easy_to_source": True,
    },
    "blood_pressure_monitor": {
        "primary": "blood pressure monitor",
        "synonyms": ["blood pressure cuff", "sphygmomanometer", "BP monitor"],
        "easy_to_source": True,
    },
    "pulse_oximeter": {
        "primary": "pulse oximeter",
        "synonyms": ["SpO2 monitor", "fingertip oximeter", "oxygen saturation monitor"],
        "easy_to_source": True,
    },
    "treadmill": {
        "primary": "treadmill",
        "synonyms": ["commercial treadmill", "fitness treadmill", "walking treadmill"],
        "easy_to_source": True,
    },
    "exercise_bike": {
        "primary": "exercise bike",
        "synonyms": ["stationary bike", "recumbent bike", "indoor cycling bike"],
        "easy_to_source": True,
    },
    "resistance_bands": {
        "primary": "resistance bands",
        "synonyms": ["exercise bands", "elastic resistance bands", "fitness bands"],
        "easy_to_source": True,
    },
    "dumbbell_set": {
        "primary": "dumbbell set",
        "synonyms": ["free weights", "hand weights", "adjustable dumbbells"],
        "easy_to_source": True,
    },
}

# ---------------------------------------------------------------------------
# Opportunity scoring weights
# Positive signals add to score; negative signals subtract.
# Final score clamped to 0–100.
# ---------------------------------------------------------------------------

SCORING_POSITIVE: dict[str, int] = {
    "rfq_or_solicitation": 20,
    "combined_synopsis": 15,
    "small_business_setaside": 15,
    "brand_name_or_equal": 15,
    "commercial_item": 10,
    "deadline_within_14_days": 10,
    "easy_to_source_product": 10,
    "clear_quantity_location": 10,
    "low_shipping_complexity": 5,
}

SCORING_NEGATIVE: dict[str, int] = {
    "pdm_required": -30,
    "technical_proposal_required": -30,
    "berry_amendment": -25,
    "manufacturing_required": -25,
    "idiq_multi_year": -20,
    "past_performance_heavily_weighted": -20,
    "testing_report_required": -20,
    "complex_medical_pharma": -20,
    "construction_service_staffing": -15,
    "unclear_specs": -10,
    "deadline_expired_or_imminent": -10,
}

# ---------------------------------------------------------------------------
# Classification thresholds (minimum score for each tier)
# Below RESEARCH_ONLY threshold → SKIP
# ---------------------------------------------------------------------------

CLASSIFICATION_THRESHOLDS: dict[str, int] = {
    "BID NOW": 60,
    "REVIEW MANUALLY": 35,
    "RESEARCH ONLY": 15,
}

# ---------------------------------------------------------------------------
# SAM.gov search defaults
# ---------------------------------------------------------------------------

MIN_CONTRACT_VALUE: int = 2_000
MAX_CONTRACT_VALUE: int = 25_000
DEFAULT_DAYS_BACK: int = 3

# Set-aside codes compatible with AMMCO certifications
SETASIDE_CODES: list[str] = [
    "SBA",      # Total Small Business Set-Aside
    "SBP",      # Partial Small Business Set-Aside
    "SDB",      # Small Disadvantaged Business
    "8A",       # 8(a) Program
    "8AN",      # 8(a) Sole Source
    "HZC",      # HUBZone Set-Aside
    "HZS",      # HUBZone Sole Source
    "WOSB",     # Women-Owned Small Business
    "EDWOSB",   # Economically Disadvantaged WOSB
    "SDVOSBC",  # Service-Disabled Veteran-Owned Small Business
    "SDVOSBS",  # SDVOSB Sole Source
]

# Notice types to actively prefer (informational — used in scoring)
PREFERRED_NOTICE_TYPES: list[str] = [
    "Solicitation",
    "Combined Synopsis/Solicitation",
    "Request for Quotation",
    "Special Notice",
    "Presolicitation",
]

# Notice types to drop completely (they are not active bid opportunities)
EXCLUDED_NOTICE_TYPES: list[str] = [
    "Award Notice",
    "Justification and Approval",
    "Sale of Surplus Property",
    "Intent to Bundle Requirements",
    "Subcontract Report",
    "Federal Assistance",
]

# Text fragments that hard-exclude a record regardless of score
HARD_EXCLUSION_KEYWORDS: list[str] = [
    "construction", "renovation", "remodel", "demolition", "grading", "paving",
    "roofing", "plumbing", "electrical work", "hvac installation", "concrete work",
    "aircraft", "missile", "ammunition", "weapon", "munition", "explosive",
    "software development", "it development", "system development", "application development",
    "staffing", "personnel services", "staff augmentation", "manpower services",
    "janitorial services", "grounds maintenance", "lawn care", "mowing services",
    "cybersecurity services", "penetration testing", "red team",
    "engineering services", "architecture services", "professional services",
]
