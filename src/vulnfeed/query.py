"""Condition validation and hit assembly.

A condition carries a term, a level floor and a limit.  Validation is strict
and total: it never raises, every malformed condition is rejected with
``{"ok": False, "reject": <reason>}`` and a rejected condition changes no
state at all - no request tally, no hit tally, no cache traffic, no meter
charge.  A well formed condition has exactly the three documented keys, a
non empty alphanumeric term, a known level floor and a limit from 1 to 50.

Assembly reads the term's posting list, keeps the records at or above the
numeric level floor, orders newest first (ties by id) and trims to the limit
only after the floor is applied, so every returned record passes the floor.
Only cache misses scan postings, and one unit is charged per posting touched.
Returned lists are fresh copies, so callers cannot mutate cached answers.
"""

from __future__ import annotations

import re

from . import Meter
from .index import RANK

TIERS = ('low', 'moderate', 'high', 'critical')
LIMIT_MAX = 50

_TERM = re.compile(r"[a-z0-9]+\Z")
_ALLOWED_KEYS = frozenset(("term", "min_cvss", "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition; never raises."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec) != _ALLOWED_KEYS:
        return False, "bad_spec"
    term = spec.get("term")
    if not isinstance(term, str) or not _TERM.match(term):
        return False, "bad_term"
    level = spec.get("min_cvss")
    if not isinstance(level, str) or level not in RANK:
        return False, "bad_level"
    limit = spec.get("limit")
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {
        "id": record["id"],
        "ts": record["ts"],
        "tier": record["tier"],
        "package": record["package"],
    }


def _cache_key(spec):
    return spec["term"], spec["min_cvss"], spec["limit"]


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    term = spec["term"]
    limit = spec["limit"]
    floor_rank = RANK[spec["min_cvss"]]
    key = _cache_key(spec)

    hits = cache.get(key)
    if hits is None:
        hits = []
        records = index["records"]
        ranks = index["ranks"]
        for record_id in index["postings"].get(term, ()):
            meter.charge(1)
            if ranks[record_id] >= floor_rank:
                hits.append(_hit(records[record_id]))
        hits.sort(key=lambda item: (-item["ts"], item["id"]))
        del hits[limit:]
        cache.put(key, hits)
    return [dict(item) for item in hits]
