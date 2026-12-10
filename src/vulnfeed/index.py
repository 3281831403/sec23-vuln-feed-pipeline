"""Inverted index over accepted records.

Token postings are ordered by the result order itself, ``(-ts, id)``, so a term
lookup can read the head of its posting list and stop.  The level floor is
answered from the rank table, so a floor query narrows the term's postings
without walking the whole corpus.  The rank table is the four documented names
in their documented order; an unknown name is never filed because intake
rejects it.

Each record is filed once, so build work is one unit per accepted record no
matter how many words its message carries or how many structures are derived.
The word list itself is not retained: the postings already answer every lookup,
and keeping a second copy of the tokens is what made a large batch expensive.

Serialisation keeps the payload compact: one tuple per record and nothing that
moves between runs.  It carries no clock reading and no indentation, so a batch
built twice serialises to identical bytes, and the derived tables are rebuilt
from the records by :func:`deserialize`.
"""

from __future__ import annotations

import json
import re

from . import Meter

TIERS = ('low', 'moderate', 'high', 'critical')
_MAGIC = "VFX2"

_RANK = {name: position for position, name in enumerate(TIERS)}
_WORD = re.compile(r"[a-z0-9]+")


def tier_rank(tier):
    """Numeric rank for a level name; unknown names sort with the lowest one."""
    return _RANK.get(tier, 0)


def _tokens(message):
    """Terms a message contributes, lowercased and split the documented way."""
    return _WORD.findall(message.lower())


def sort_key(record):
    """The canonical result order: newest first, then acceptance order."""
    return (-record["ts"], record["id"])


def _structure(records, postings):
    ranks = [tier_rank(record["tier"]) for record in records]
    by_tier = {rank: [] for rank in range(len(TIERS))}
    for position, rank in enumerate(ranks):
        by_tier[rank].append(position)
    for term, positions in postings.items():
        positions.sort(key=lambda position: sort_key(records[position]))
    return {
        "records": list(records),
        "ranks": ranks,
        "by_tier": by_tier,
        "postings": postings,
        "vocab": sorted(postings),
    }


def build(records, meter=None):
    """Build the index; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for record in records:
        meter.charge(1)
        position = record["id"]
        for word in dict.fromkeys(_tokens(record["message"])):
            postings.setdefault(word, []).append(position)
    return _structure(records, postings)


def serialize(index):
    """Write the index out as bytes."""
    payload = {
        "magic": _MAGIC,
        "records": [
            [record["ts"], record["tier"], record["package"], record["message"]]
            for record in index["records"]
        ],
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    records = [
        {"id": position, "ts": ts, "tier": tier, "package": package, "message": message}
        for position, (ts, tier, package, message) in enumerate(payload["records"])
    ]
    return build(records)
