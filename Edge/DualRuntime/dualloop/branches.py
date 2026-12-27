"""Optional bounded speculative search. Worker worlds have no robot access."""

from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import multiprocessing as mp
import time, os
from .experience import candidate, signature


def snapshot(b):
    import mujoco as mj, numpy as np

    kind = mj.mjtState.mjSTATE_INTEGRATION
    x = np.empty(mj.mj_stateSize(b.m, kind))
    mj.mj_getState(b.m, b.d, x, kind)
    return x.tolist()


def restore(b, state):
    import mujoco as mj, numpy as np

    kind = mj.mjtState.mjSTATE_INTEGRATION
    if len(state) != mj.mj_stateSize(b.m, kind):
        raise ValueError("snapshot mismatch")
    mj.mj_setState(b.m, b.d, np.array(state), kind)
    mj.mj_forward(b.m, b.d)


def init(stop):
    global cancelled
    cancelled = stop


def probe(payload):
    from . import demo
    from .engine import Control, State
    from .skills import registry
    from threading import Condition
    from types import SimpleNamespace

    seed, goal, code, state, x, until = payload
    demo.guard()
    order = demo.order(seed, goal)
    engine = SimpleNamespace(
        reg=registry(),
        cv=Condition(),
        policy=None,
        state=State(),
        emit=lambda *a, **kw: None,
    )
    c = Control(engine, (1, 0, order, until, None))
    c.bind(code)

    def check():
        if cancelled.is_set() or time.monotonic() > until:
            raise InterruptedError()

    c.check = check
    c.select_candidates = lambda *args: [x]
    if cancelled.is_set():
        return "cancelled"
    b = demo.World(*demo.sample(seed)[:3])
    try:
        b.vision = "raw"
        b.remember = True
        restore(b, state)
        r = demo.run_one(b, demo.actions[goal], "new", c)
        return "ok" if r["ok"] else r["stage"]
    except InterruptedError:
        return "cancelled"
    finally:
        b.close()


class BranchPool:
    def __init__(self, workers):
        if not 1 <= workers <= 2:
            raise ValueError("workers must be 1 or 2")
        self.workers = workers
        ctx = mp.get_context("spawn")
        self.stop = ctx.Event()
        self.executor = (
            ProcessPoolExecutor(
                workers, mp_context=ctx, initializer=init, initargs=(self.stop,)
            )
            if workers > 1
            else None
        )

    def close(self):
        self.stop.set()
        if self.executor:
            self.executor.shutdown(wait=True, cancel_futures=True)

    def prioritize(self, c, b, items, p95, stats):
        if not self.executor or len(items) < 2:
            return items
        if p95 and (c.until - time.monotonic()) * 1000 < 3 * p95:
            return items
        if (
            hasattr(os, "getloadavg")
            and os.getloadavg()[0] > (os.cpu_count() or 1) * 0.85
        ):
            return items
        if (
            hasattr(os, "sysconf")
            and os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") < 1024**3
        ):
            return items
        self.stop.clear()
        state = snapshot(b)
        # Only reorder. Speculation cannot approve a motion or invalidate the original fallback.
        jobs = {}
        try:
            for x in items[: self.workers]:
                c.check()
                jobs[
                    self.executor.submit(
                        probe, (c.order.seed, c.goal, c.code, state, x, c.until)
                    )
                ] = x
            stats["submitted"] = len(jobs)
            todo = set(jobs)
            while todo:
                c.check()
                done, todo = wait(todo, 0.05, return_when=FIRST_COMPLETED)
                for f in sorted(done, key=lambda f: items.index(jobs[f])):
                    if f.result() == "ok":
                        return [jobs[f]] + [x for x in items if x != jobs[f]]
            return items
        finally:
            self.stop.set()
            for f in jobs:
                f.cancel()
            if jobs:
                wait(jobs)
            stats["branches"] = [
                f.result() if not f.cancelled() and not f.exception() else "discarded"
                for f in jobs
            ]


class Selector:
    def __init__(self, c, memory, version, pool, limit, failed=None):
        self.failed = failed
        self.c = c
        self.memory = memory
        self.version = version
        self.pool = pool
        self.limit = limit
        self.stats = {}

    def __call__(self, b, o, k, items):
        self.context = signature(o, k, self.c.goal)
        items = list(dict.fromkeys(map(candidate, items)))
        self.exact = (
            self.memory.scope,
            tuple(snapshot(b)),
            str(self.c.order),
            k,
            tuple(self.context),
            tuple(o["xyz"]),
            tuple(o["size_mm"]),
            tuple(items),
        )
        if self.failed is not None:
            fresh = [x for x in items if (self.exact, x) not in self.failed]
            self.stats["skipped"] = len(items) - len(fresh)
            items = fresh
        ranked, p95 = self.memory.rank(self.context, items, self.version)
        remaining = (self.c.until - time.monotonic()) * 1000
        budget = min(len(items), self.limit)
        if p95:
            budget = min(budget, max(1, int(remaining * 0.8 / max(1, p95))))
        self.stats.update(
            total=len(items), budget=budget, p95_ms=p95, reordered=ranked != items
        )
        ranked = ranked[:budget]
        if self.pool.executor:
            try:
                ranked = self.pool.prioritize(self.c, b, ranked, p95, self.stats)
            except Exception as e:
                self.c.check()
                self.stats["fallback"] = str(e)
        return ranked
