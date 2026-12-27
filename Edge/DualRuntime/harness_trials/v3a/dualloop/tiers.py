"""Opt-in CPU asset pool. Single scheduling owner; worker may only deserialize.
Hot = pinned by live leases, warm = idle resident, cold = reload from source.
The budget covers registered payloads, not Python/allocator overhead.
"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from time import monotonic_ns as clock
from threading import Event


@dataclass(frozen=True)
class Epoch:
    world: str
    branch: str
    task: str
    revision: int
    phase_seq: int
    reads: tuple


@dataclass
class Slot:
    value: object
    size: int
    cost: int
    last: int
    hits: int = 0
    pins: int = 0


class Pool:
    def __init__(self, budget):
        self.budget = budget
        self.entries = {}
        self.stats = Counter()
        self.executor = ThreadPoolExecutor(1, thread_name_prefix="cold")
        self.ticket = None
        self.epoch = None
        self.future_keys = ()
        self.peak = 0

    @property
    def used(self):
        return sum(s.size for s in self.entries.values())

    def bind(self, epoch, future_keys=()):
        if self.epoch != epoch:
            self.cancel()
            self.epoch = epoch
        self.future_keys = tuple(future_keys)

    def cancel(self):
        self.epoch = None
        self.future_keys = ()
        if self.ticket:
            self.ticket[2].set()
            self.stats["discard"] += 1
            self.ticket[3].cancel()
            self.ticket = None

    def trim(self, limit):
        now = clock()

        def rank(k):
            s = self.entries[k]
            return (
                k in self.future_keys,
                (1 + min(s.hits, 8)) * s.cost / (s.size * (1 + (now - s.last) / 1e9)),
            )

        while self.used > limit:
            key = min(
                (k for k, s in self.entries.items() if not s.pins),
                key=rank,
                default=None,
            )
            if key is None:
                return False
            del self.entries[key]
            self.stats["evicted"] += 1
        return True

    @staticmethod
    def load(loader, size):
        start = clock()
        return Slot(loader(), size, clock() - start, clock())

    def reserve(self, epoch, key, size, loader, at=0):
        if (
            epoch is None
            or epoch != self.epoch
            or self.ticket
            or key in self.entries
            or not 0 < size <= self.budget - self.used
        ):
            return False
        stop = Event()

        def prepare():
            if not stop.wait(max(0, at - clock()) / 1e9):
                return self.load(loader, size)

        self.ticket = (key, size, stop, self.executor.submit(prepare))
        self.stats["reserved"] += 1
        return True

    @contextmanager
    def lease(self, epoch, key, size, loader):
        if epoch is None or epoch != self.epoch:
            raise RuntimeError("stale request")
        if not 0 < size <= self.budget:
            raise MemoryError(key)
        s = self.entries.get(key)
        if s is None:
            if self.ticket and self.ticket[0] == key:
                _, n, stop, f = self.ticket
                self.ticket = None
                if n != size:
                    stop.set()
                    raise ValueError("inconsistent size")
                if not f.done():
                    stop.set()
                try:
                    s = f.result()
                except Exception:
                    self.stats["fallback"] += 1
                if s is not None:
                    self.stats["prepared"] += 1
            if self.ticket and self.used + size + self.ticket[1] > self.budget:
                self.ticket[2].set()
                self.ticket[3].cancel()
                self.ticket = None
                self.stats["discard"] += 1
            if not self.trim(self.budget - size):
                raise MemoryError(key)
            if s is None:
                s = self.load(loader, size)
                self.stats["foreground"] += 1
            self.entries[key] = s
            self.peak = max(self.peak, self.used)
        else:
            self.stats["warm"] += 1
        s.pins += 1
        s.hits += 1
        try:
            yield s.value
        finally:
            s.last = clock()
            s.pins -= 1

    def close(self):
        self.cancel()
        self.executor.shutdown(wait=True)
        if any(s.pins for s in self.entries.values()):
            raise RuntimeError("unreleased asset")
        self.entries.clear()
