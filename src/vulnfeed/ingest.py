"""Intake for raw collector output.

The collector hands over one text line per event, four pipe separated segments:
timestamp, level, package and message.  A line is kept only when every segment
passes the same checks the reference reader applies; the first failed check
decides the reject reason:

    bad_fields  - not exactly four pipe separated segments
    bad_ts      - timestamp not ten digits, or outside 1600000000..1900000000
    bad_tier    - level name not one of low/moderate/high/critical
    bad_package - package not matching [a-z][a-z0-9_-]{1,15}
    empty_text  - message empty once whitespace is collapsed
    long_text   - collapsed message longer than 120 characters

Accepted levels are normalised to lower case and messages have their whitespace
collapsed.  Each line processed costs one unit, whether kept or rejected.
"""

from __future__ import annotations

import re

from . import Meter

TIERS = ('low', 'moderate', 'high', 'critical')

_TS = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")

_TS_MIN = 1600000000
_TS_MAX = 1900000000
_MESSAGE_MAX = 120


def clean_message(message):
    """Collapse runs of whitespace inside a message."""
    return " ".join(message.split())


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the
    number of lines dropped for it; ids are assigned in acceptance order
    starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}

    def reject(code):
        reasons[code] = reasons.get(code, 0) + 1

    for line in lines:
        meter.charge(1)
        text = line.strip()
        parts = text.split("|")
        if len(parts) != 4:
            reject("bad_fields")
            continue
        ts_text, tier_text, entity, message_text = parts

        if not _TS.match(ts_text):
            reject("bad_ts")
            continue
        ts = int(ts_text)
        if not _TS_MIN <= ts <= _TS_MAX:
            reject("bad_ts")
            continue

        tier = tier_text.lower()
        if tier not in TIERS:
            reject("bad_tier")
            continue

        if not _ENTITY.match(entity):
            reject("bad_package")
            continue

        message = clean_message(message_text)
        if not message:
            reject("empty_text")
            continue
        if len(message) > _MESSAGE_MAX:
            reject("long_text")
            continue

        records.append(
            {
                "id": len(records),
                "ts": ts,
                "tier": tier,
                "package": entity,
                "message": message,
            }
        )
    return records, reasons
