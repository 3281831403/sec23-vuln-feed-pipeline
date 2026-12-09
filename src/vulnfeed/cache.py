"""Bounded store for assembled result lists.

The store is keyed by the full condition (term, level floor, limit).  It is a
deterministic least-recently-used store: ``get`` marks a resident as fresh and
when a new entry would exceed the capacity the least recently used resident is
evicted.  Eviction is therefore independent of hash ordering and arrival
randomness, so the same sequence of conditions always leaves the same
residents, including at capacity zero where nothing is retained.

Values are copied on the way in and on the way out, so a caller mutating a
returned list can never reach a later answer through the store.
"""

from __future__ import annotations

from collections import OrderedDict


class Cache:
    """A small key/value store with bounded resident count and LRU eviction."""

    def __init__(self, capacity=8):
        self.capacity = int(capacity)
        self._data = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            self._data.move_to_end(key)
            return [dict(item) for item in self._data[key]]
        self.misses += 1
        return None

    def put(self, key, value):
        stored = [dict(item) for item in value]
        if key in self._data:
            self._data[key] = stored
            self._data.move_to_end(key)
            return
        if self.capacity <= 0:
            return
        self._data[key] = stored
        while len(self._data) > self.capacity:
            self._data.popitem(last=False)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data.keys())
