"""
Trash Pickup Service - Core logic for looking up Nashville trash/recycling
schedules via the ReCollect API.
"""

import re
import requests
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field
from typing import Optional


AREA = "NashvilleTN"
RECOLLECT_BASE = "https://api.recollect.net/api"
ADDRESS_SUGGEST_URL = f"{RECOLLECT_BASE}/areas/{AREA}/services/waste/address-suggest"

# In-memory address suggestion cache
_address_cache: dict[str, list[dict]] = {}


@dataclass
class PickupEvent:
    """A single pickup event (one day)."""
    day: str
    services: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "day": self.day,
            "services": self.services,
            "details": self.details,
        }


@dataclass
class Place:
    """A resolved address/parcel from ReCollect."""
    place_id: str
    service_id: int
    name: str
    parcel_id: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "place_id": self.place_id,
            "service_id": self.service_id,
            "name": self.name,
            "parcel_id": self.parcel_id,
        }


def _normalize_address(address: str) -> str:
    """Strip city, state, zip suffixes that confuse ReCollect's suggest API."""
    # Remove state abbreviations and zip codes
    cleaned = re.sub(r',?\s*(TN|Tennessee)\s*\d{0,5}[-\d]*\s*$', '', address, flags=re.IGNORECASE)
    # Remove trailing ", Nashville" or ", City" — ReCollect adds its own
    cleaned = re.sub(r',?\s*(Nashville|Goodlettsville|Antioch|Hermitage|Madison|Old Hickory|Brentwood)\s*$', '', cleaned, flags=re.IGNORECASE)
    return cleaned.strip().rstrip(',').strip()


def _query_suggest(query: str) -> list[dict]:
    """Raw ReCollect address-suggest call with caching."""
    if query in _address_cache:
        return _address_cache[query]
    try:
        resp = requests.get(
            ADDRESS_SUGGEST_URL,
            params={"q": query, "locale": "en-US"},
            timeout=10,
        )
        resp.raise_for_status()
        raw = resp.json()
        _address_cache[query] = raw
        return raw
    except requests.RequestException:
        return []


def suggest_addresses(query: str) -> list[Place]:
    """Search for addresses matching a query string.

    Tries the full query first, then falls back to a normalized version
    (without city/state/zip) since ReCollect is picky about format.
    """
    raw = _query_suggest(query)
    if not raw:
        normalized = _normalize_address(query)
        if normalized != query:
            raw = _query_suggest(normalized)

    return [
        Place(
            place_id=item["place_id"],
            service_id=item["service_id"],
            name=item["name"],
            parcel_id=item.get("parcel_id"),
        )
        for item in raw
    ]


def fetch_events(
    place_id: str,
    service_id: int,
    after: Optional[str] = None,
    before: Optional[str] = None,
) -> list[PickupEvent]:
    """Fetch pickup events for a resolved place."""
    today = datetime.now(timezone.utc).date()
    if after is None:
        after = today.isoformat()
    if before is None:
        before = (today + timedelta(days=60)).isoformat()

    url = f"{RECOLLECT_BASE}/places/{place_id}/services/{service_id}/events"
    try:
        resp = requests.get(
            url,
            params={"locale": "en-US", "after": after, "before": before},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException:
        return []

    events = []
    for raw_event in data.get("events", []):
        day = raw_event.get("day", "")
        flags = raw_event.get("flags", [])
        services = [f["subject"] for f in flags if "subject" in f]
        details = {}
        for f in flags:
            name = f.get("name", f.get("subject", "unknown"))
            details[name] = {
                "subject": f.get("subject", ""),
                "color": f.get("color", ""),
            }
        events.append(PickupEvent(day=day, services=services, details=details))

    return events


def get_schedule(address: str, days: int = 60) -> dict:
    """High-level: look up address, fetch upcoming events, return dict."""
    places = suggest_addresses(address)
    if not places:
        return {"error": "No matching address found", "query_address": address}

    place = places[0]
    today = datetime.now(timezone.utc).date()
    after = today.isoformat()
    before = (today + timedelta(days=days)).isoformat()

    events = fetch_events(place.place_id, place.service_id, after=after, before=before)

    # Find next pickup per service type
    next_pickups = {}
    for event in events:
        for svc in event.services:
            if svc not in next_pickups:
                next_pickups[svc] = event.day

    return {
        "query_address": address,
        "resolved_address": place.name,
        "place_id": place.place_id,
        "service_id": place.service_id,
        "next_pickups": next_pickups,
        "event_count": len(events),
        "events": [e.to_dict() for e in events],
        "all_matches": [p.to_dict() for p in places],
    }


if __name__ == "__main__":
    import json
    import sys

    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "1000 fatherland"
    result = get_schedule(query)
    print(json.dumps(result, indent=2))
