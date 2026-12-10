"""Bounded store for assembled result lists.

The store is keyed by an opaque key the caller builds.  When the store is full
the oldest resident is dropped, so a burst of distinct conditions cannot grow
it without bound.  A fixed eviction order keeps the store reproducible from run
to run; picking a victim at random made the resident set depend on the visit
order even when every answer was correct.

Values are handed to :mod:`vulnfeed.query` as an immutable tuple of hit dicts.
The query layer copies the hits before they leave the pipeline, so a caller
that edits a returned list can never edit what the next lookup sees.
"""

from __future__ import annotations

from collections import OrderedDict


class Cache:
    """A small key/value store with bounded resident count."""

    def __init__(self, capacity=8):
        self.capacity = max(0, int(capacity))
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, value):
        if self.capacity <= 0:
            # A zero resident limit means nothing is retained; the answer still
            # has to be produced, just not remembered.
            return
        if key in self._data:
            del self._data[key]
        while len(self._data) >= self.capacity:
            self._data.popitem(last=False)
        self._data[key] = value

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return sorted(self._data, key=repr)
