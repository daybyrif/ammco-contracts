"""
Opportunity Tracker — persistent JSON store for tracking opportunity status across runs.

Statuses:
  new           — first time seen, not yet reviewed
  reviewed      — human has looked at it
  skipped       — human decided not to bid
  bid_submitted — bid/quote has been submitted
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

TRACKER_PATH = Path("data") / "opportunity_tracker.json"
VALID_STATUSES = ("new", "reviewed", "skipped", "bid_submitted")


class OpportunityTracker:
    def __init__(self, path: Path = TRACKER_PATH):
        self.path = path
        self._db: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                with open(self.path, encoding="utf-8") as f:
                    self._db = json.load(f)
                logger.debug("Tracker loaded %d records from %s", len(self._db), self.path)
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Could not load tracker (%s) — starting fresh", exc)
                self._db = {}
        else:
            self._db = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._db, f, indent=2, default=str)
        logger.debug("Tracker saved %d records to %s", len(self._db), self.path)

    def is_seen(self, uid: str) -> bool:
        return uid in self._db

    def get_status(self, uid: str) -> str | None:
        record = self._db.get(uid)
        return record.get("status") if record else None

    def mark_seen(self, uid: str, opp: dict) -> None:
        """Register an opportunity; preserves existing status if already tracked."""
        now = datetime.now(timezone.utc).isoformat()
        if uid not in self._db:
            self._db[uid] = {
                "uid": uid,
                "title": opp.get("title", ""),
                "agency": opp.get("agency", ""),
                "status": "new",
                "classification": opp.get("classification", ""),
                "score": opp.get("opportunity_score", 0),
                "first_seen": now,
                "last_seen": now,
            }
        else:
            # Update mutable fields but preserve human-set status
            self._db[uid]["last_seen"] = now
            self._db[uid]["classification"] = opp.get(
                "classification", self._db[uid].get("classification", "")
            )
            self._db[uid]["score"] = opp.get(
                "opportunity_score", self._db[uid].get("score", 0)
            )

    def update_status(self, uid: str, status: str) -> bool:
        if status not in VALID_STATUSES:
            logger.error("Invalid status '%s'. Valid: %s", status, VALID_STATUSES)
            return False
        if uid not in self._db:
            logger.warning("UID '%s' not found in tracker", uid)
            return False
        self._db[uid]["status"] = status
        self._db[uid]["status_updated"] = datetime.now(timezone.utc).isoformat()
        self.save()
        return True

    def get_by_status(self, status: str) -> list[dict]:
        return [r for r in self._db.values() if r.get("status") == status]

    def get_all(self) -> list[dict]:
        return list(self._db.values())

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {s: 0 for s in VALID_STATUSES}
        for rec in self._db.values():
            s = rec.get("status", "new")
            counts[s] = counts.get(s, 0) + 1
        return counts
