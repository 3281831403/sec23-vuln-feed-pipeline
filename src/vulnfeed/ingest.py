"""Intake for raw collector output.

The collector hands over one text line per event, four pipe separated segments:
timestamp, level, package and message.  Intake is the trust boundary: every
segment is checked against the documented shape, and a line that fails is
counted under the reason it failed rather than being kept in a half-parsed
state.  A timestamp that does not parse, a level outside the four names, a
package outside the documented identifier shape, and an empty or oversized
message each have their own reason code.

Each line costs one unit to receive.  Normalising the accepted record into the
index is charged by :mod:`vulnfeed.index`, one unit per record filed.
"""

from __future__ import annotations

import re
import sys

from . import Meter

TIERS = ('low', 'moderate', 'high', 'critical')
REASON_CODES = ('bad_fields', 'bad_ts', 'bad_tier', 'bad_package', 'empty_text', 'long_text')

_TS = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")
_WORD = re.compile(r"[a-z0-9]+")
_TS_MIN = 1600000000
_TS_MAX = 1900000000
_MESSAGE_MAX = 120

_TIER_BY_LOWER = {name: name for name in TIERS}


def clean_message(message):
    """Collapse runs of whitespace inside a message."""
    return " ".join(message.split())


def tokens(message):
    """Split a normalised message into the terms the index accepts."""
    return _WORD.findall(message.lower())


def parse_line(raw_line, next_id, meter=None):
    """Read one raw line.

    Returns ``(record, reason)``; exactly one of them is ``None``.  ``reason``
    is one of :data:`REASON_CODES`.
    """
    meter = meter if meter is not None else Meter()
    meter.charge(1)
    parts = raw_line.strip().split("|")
    if len(parts) != 4:
        return None, "bad_fields"
    ts_text, tier_text, entity, message = parts
    if not _TS.match(ts_text):
        return None, "bad_ts"
    ts = int(ts_text)
    if not _TS_MIN <= ts <= _TS_MAX:
        return None, "bad_ts"
    tier = _TIER_BY_LOWER.get(tier_text.lower())
    if tier is None:
        return None, "bad_tier"
    if not _ENTITY.match(entity):
        return None, "bad_package"
    message = clean_message(message)
    if not message:
        return None, "empty_text"
    if len(message) > _MESSAGE_MAX:
        return None, "long_text"
    return {
        "id": next_id,
        "ts": ts,
        "tier": tier,
        "package": sys.intern(entity),
        "message": message,
    }, None


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the number
    of lines dropped for it; ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}
    for raw_line in lines:
        record, reason = parse_line(raw_line, len(records), meter=meter)
        if reason is not None:
            reasons[reason] = reasons.get(reason, 0) + 1
        else:
            records.append(record)
    return records, reasons
