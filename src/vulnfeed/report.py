"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat.  It carries exactly the eleven documented counters, no wall clock field
and no environment specific value, which is why rendering the same state
twice - or the same batch built twice - yields the identical text.
"""

from __future__ import annotations

import json

_TOP_PACKAGES = 3


def _top_packages(records):
    """At most three packages with the most records, names ascending on ties."""
    counts = {}
    for record in records:
        package = record["package"]
        counts[package] = counts.get(package, 0) + 1
    ordered = sorted(counts, key=lambda package: (-counts[package], package))
    return ordered[:_TOP_PACKAGES]


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache_stats = state["cache"].stats()
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": int(stats.get("accepted", 0)),
        "terms": len(state["index"]["postings"]),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache_stats["hits"]),
        "cache_misses": int(cache_stats["misses"]),
        "top_packages": _top_packages(state["records"]),
        "version": "1",
    }


def render(report):
    """Render a summary as canonical, deterministic text."""
    return json.dumps(report, indent=1, sort_keys=True)
