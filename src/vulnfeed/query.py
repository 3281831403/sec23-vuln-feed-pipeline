"""Condition validation and hit assembly.

A condition carries a term, a level floor and a limit, and nothing else.  The
search entry point is the only caller, so validation is the trust boundary:
it checks every segment, rejects unknown level names and out-of-range limits,
and refuses a condition carrying a key the pipeline does not understand.  A
rejected condition never reaches :func:`run`.

Assembly reads the term's postings, which are already in result order
(``(-ts, id)``), drops entries below the floor, and stops as soon as the limit
is reached.  The level bucket is available for a floor query, but the ordered
term postings make a second walk over the corpus unnecessary either way.

Result lists are cached per (term, floor, limit).  The stored value is a tuple
of hit dicts; every call hands the caller fresh dicts, so editing a returned
list cannot change what a later call sees.
"""

from __future__ import annotations

import re

from . import Meter

TIERS = ('low', 'moderate', 'high', 'critical')
LIMIT_MIN = 1
LIMIT_MAX = 50
SPEC_KEYS = frozenset(("term", "min_cvss", "limit"))

_RANK = {name: position for position, name in enumerate(TIERS)}
_TERM = re.compile(r"[a-z0-9]+\Z")


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec) != SPEC_KEYS:
        return False, "bad_spec"
    term = spec["term"]
    if not isinstance(term, str) or not _TERM.match(term):
        return False, "bad_term"
    floor = spec["min_cvss"]
    if not isinstance(floor, str) or floor not in _RANK:
        return False, "bad_level"
    limit = spec["limit"]
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not LIMIT_MIN <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {
        "id": record["id"],
        "ts": record["ts"],
        "tier": record["tier"],
        "package": record["package"],
    }


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    term = spec["term"]
    limit = spec["limit"]
    floor = spec["min_cvss"]
    key = (term, floor, limit)
    cached = cache.get(key)
    if cached is not None:
        return [dict(hit) for hit in cached]

    records = index["records"]
    ranks = index["ranks"]
    floor_rank = _RANK[floor]
    chosen = []
    for position in index["postings"].get(term, ()):
        if floor_rank and ranks[position] < floor_rank:
            continue
        chosen.append(position)
        if len(chosen) >= limit:
            break
    hits = tuple(_hit(records[position]) for position in chosen)
    meter.charge(len(hits) + 1)
    cache.put(key, hits)
    return [dict(hit) for hit in hits]
