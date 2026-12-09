"""Inverted index over accepted records.

Each record is filed under one numeric level rank (low=0 .. critical=3) and
each of its tokens (lower-cased runs of ``[a-z0-9]+``, the same rule the
reference reader uses) gets a posting list of record ids.  A lookup therefore
touches only the postings of its term instead of scanning every record.

The index holds exactly the structures a query needs: the accepted records,
their ranks and the postings.  Nothing is duplicated, which keeps the peak
footprint flat when the collector replays a busy hour.

Serialisation is canonical JSON: no wall clock field, sorted keys and compact
separators, so the same batch always produces the identical bytes.  Postings
are rebuilt from the records on reload rather than stored, which keeps the
archive small while round-tripping an equivalent index.
"""

from __future__ import annotations

import json
import re

from . import Meter

TIERS = ('low', 'moderate', 'high', 'critical')
RANK = {name: position for position, name in enumerate(TIERS)}

_MAGIC = "VFX1"
_WORD = re.compile(r"[a-z0-9]+")


def tier_rank(tier):
    """Numeric rank for a level name; unknown names sort with the lowest one."""
    return RANK.get(tier, 0)


def tokenize(message):
    """Lower-cased alphanumeric token runs, matching the reference reader."""
    return _WORD.findall(message.lower())


def _structure(records, postings=None):
    if postings is None:
        postings = {}
        for record in records:
            for token in set(tokenize(record["message"])):
                postings.setdefault(token, []).append(record["id"])
    return {
        "records": list(records),
        "ranks": [tier_rank(record["tier"]) for record in records],
        "postings": postings,
    }


def build(records, meter=None):
    """Build the index; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for record in records:
        meter.charge(1)
        for token in set(tokenize(record["message"])):
            postings.setdefault(token, []).append(record["id"])
    return _structure(records, postings)


def serialize(index):
    """Write the index out as canonical, deterministic bytes."""
    payload = {
        "magic": _MAGIC,
        "records": [
            [record["id"], record["ts"], record["tier"], record["package"], record["message"]]
            for record in index["records"]
        ],
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    records = [
        {"id": rid, "ts": ts, "tier": tier, "package": package, "message": message}
        for rid, ts, tier, package, message in payload["records"]
    ]
    return _structure(records)
