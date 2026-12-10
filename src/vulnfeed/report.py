"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat: counters, the request tally, the resident-cache tally, the index word
count and the busiest packages.  It is rendered with a stable layout because it
is pasted into incident tickets, so two builds of the same batch must render to
the same text: no field carries a clock reading or anything else that moves
between runs.
"""

from __future__ import annotations

import json

FIELDS = (
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "terms",
    "requests",
    "hits",
    "cache_hits",
    "cache_misses",
    "top_packages",
    "version",
)

TOP_PACKAGES = 3


def top_packages(state, limit=TOP_PACKAGES):
    """The busiest package names, ties broken by name."""
    counts = {}
    for record in state["records"]:
        package = record["package"]
        counts[package] = counts.get(package, 0) + 1
    ordered = sorted(counts, key=lambda name: (-counts[name], name))
    return ordered[:limit]


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache_stats = state["cache"].stats()
    accepted = int(stats.get("accepted", 0))
    rejected = int(stats.get("rejected", 0))
    return {
        "accepted": accepted,
        "rejected": rejected,
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": accepted,
        "terms": len(state["index"]["vocab"]),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache_stats["hits"]),
        "cache_misses": int(cache_stats["misses"]),
        "top_packages": top_packages(state),
        "version": "1",
    }


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
