"""One bounded CPU HSV scratch slot. Only the motion thread consumes it."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic_ns
from dataclasses import dataclass
from .contracts import ReservationKey
from .forecast import ForecastConfig


def defaults():
    return ForecastConfig(
        guard_ns=5_000_000,
        next_stage={
            "approach": "descend",
            "close": "lift",
            "lift": "carry",
            "carry": "hold",
        },
        fixed_offsets_ns={k: 0 for k in ("descend", "lift", "carry", "hold")},
    )


def allocate(shape):
    import numpy as np

    x = np.empty(shape, dtype=np.uint8)
    x.fill(0)
    return x


@dataclass
class Ticket:
    key: ReservationKey
    target: str
    stop: Event
    due: int = 0
    future: object = None
    buffer: object = None
    consumed: bool = False


class Workspace:
    def __init__(self, c):
        self.c = c
        self.policy = c.e.policy
        self.pool = ThreadPoolExecutor(1, thread_name_prefix="hsv")
        self.next = self.current = None
        self.shape = None
        self.disabled = False

    def _versions(self):
        return tuple(sorted(getattr(self.c, "read_versions", {}).items()))

    def _valid(self, t):
        return (
            self.c.rev == self.c.e.state.revision
            and t.key.branch_id == self.c.branch_id
            and t.key.world_id == self.c.world_id
            and t.key.phase_seq + 1 == self.c._phase_seq
            and t.key.read_versions == self._versions()
        )

    def release(self, t):
        if not t:
            return
        t.stop.set()
        if t.future:
            t.future.cancel()
        self.policy.reservations.release(t.key, now_ns=monotonic_ns())
        self.c.emit("scratch_release", stage=t.target, used=t.consumed)
        t.buffer = None

    def phase(self, phase, plan):
        self.release(self.current)
        self.current = None
        t, self.next = self.next, None
        if not self.disabled and t and t.target == phase and self._valid(t):
            self.current = t
        else:
            self.release(t)
        if self.disabled or not plan or not plan.should_prepare or self.shape is None:
            return
        c = self.c
        key = ReservationKey(
            c.world_id,
            c.branch_id,
            str(c.id),
            c.rev,
            c._phase_seq,
            self._versions(),
            "hsv",
        )
        t = Ticket(key, plan.stage, Event(), plan.start_at_ns)
        shape = self.shape
        size = shape[0] * shape[1] * 3
        if size > 2**20:
            return
        self.policy.reservations.reserve(key, now_ns=monotonic_ns(), bytes=size)
        self.next = t

        def prepare():
            if t.stop.wait(max(0, (plan.start_at_ns - monotonic_ns()) / 1e9)):
                return None
            if c.rev != c.e.state.revision:
                return None
            start = monotonic_ns()
            buf = allocate(shape)
            end = monotonic_ns()
            return buf, start, end

        t.future = self.pool.submit(prepare)

    def get(self, shape):
        if self.disabled:
            return None
        self.shape = tuple(shape)
        t = self.current
        if not t or not self._valid(t):
            return None
        if t.buffer is not None:
            return t.buffer if t.buffer.shape == self.shape else None
        start = monotonic_ns()
        try:
            value = (
                t.future.result()
                if t.future.done() and not t.future.cancelled()
                else None
            )
        except Exception as error:
            self.disabled = True
            self.c.emit("scratch_disabled", reason=type(error).__name__)
            self.release(t)
            self.current = None
            self.release(self.next)
            self.next = None
            return None
        if value is None or value[0].shape != self.shape:
            self.release(t)
            self.current = None
            self.c.emit("scratch_miss", stage=t.target)
            return None
        buf, began, ended = value
        if not self.policy.reservations.activate(t.key, now_ns=start):
            return None
        t.buffer = buf
        t.consumed = True
        f = self.policy.forecaster
        f.observe_setup(ended - began, stage=t.target)
        f.observe_queue(max(0, began - t.due), stage=t.target)
        self.c.emit(
            "scratch_hit",
            stage=t.target,
            bytes=buf.nbytes,
            setup_ns=ended - began,
            ready_early_ns=start - ended,
        )
        return buf

    def close(self):
        self.release(self.current)
        self.release(self.next)
        self.current = self.next = None
        self.pool.shutdown(wait=True)
