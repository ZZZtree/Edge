import unittest
from types import SimpleNamespace as NS
from concurrent.futures import Future
from threading import Event
from dualloop.body_gate import LeaseManager
from dualloop.dispatch import literal
from dualloop.forecast import ReservationManager
from dualloop.perception_gate import PerceptionGate
from dualloop.perception_shadow import PerceptionShadow
from dualloop.workspace import Workspace


class LiveTests(unittest.TestCase):
    def test_literal(self):
        s = "请把黄色细柱抬升10厘米并保持"
        self.assertEqual(literal(s, 20), "近降捏升持")
        for x in (
            "不要" + s,
            s + "然后放下",
            s.replace("黄色细柱", "它"),
            s.replace("10", "12"),
        ):
            self.assertIsNone(literal(x, 20))
        self.assertIsNone(literal(s, 0))

    def test_expiry_does_not_allow_reacquire(self):
        m = LeaseManager()
        self.assertTrue(m.acquire_all("a", ("arm",), now_ns=0, ttl_ns=10)[0])
        self.assertFalse(m.acquire_all("a", ("arm",), now_ns=11)[0])
        self.assertFalse(m.acquire_all("b", ("zone", "arm"), now_ns=12)[0])
        self.assertTrue(m.acquire_all("c", ("zone",), now_ns=13)[0])
        m.release("a", confirm=True)
        self.assertTrue(m.acquire_all("b", ("arm",), now_ns=14)[0])

    def test_change_expiration_and_mandatory(self):
        import numpy as np

        w = NS(d=NS(time=0.0), seed=0)
        rgb = np.zeros((16, 16, 3), dtype=np.uint8)
        depth = np.ones((16, 16))
        w.capture = lambda d: [(rgb, depth)]
        calls = []

        def detect(*a, **kw):
            calls.append(w.d.time)
            return {"xyz": (0, 0, 0)}

        state = NS(phase="idle")
        p = PerceptionShadow(
            w, PerceptionGate(), detect_fn=detect, control=NS(e=NS(state=state))
        )

        def frame(t):
            w.d.time = t
            p.observe(w.d)

        for t in (0, 0.02, 0.04, 0.06, 0.08):
            frame(t)
        self.assertEqual(len(calls), 3)
        frame(0.18)
        self.assertEqual(len(calls), 4)
        frame(0.19)
        self.assertEqual(len(calls), 4)
        rgb[3, 3, 0] = 1
        frame(0.20)
        self.assertEqual(len(calls), 5)
        for t in (0.21, 0.22, 0.23, 0.24):
            frame(t)
        state.phase = "close"
        n = len(calls)
        frame(0.25)
        self.assertEqual(len(calls), n + 1)

    def test_branch(self):
        p = PerceptionShadow(None, PerceptionGate(), detect_fn=None)
        p._cached_views = p._last_obs = p._pending = object()
        p.reset_branch()
        for x in (p._cached_views, p._last_obs, p._pending):
            self.assertIsNone(x)

    def workspace(self):
        m = ReservationManager()
        c = NS(
            id=1,
            rev=1,
            world_id="world",
            branch_id="b",
            _phase_seq=1,
            e=NS(policy=NS(reservations=m), state=NS(revision=1)),
            emit=lambda *a, **kw: None,
            read_versions={"target": 1},
        )
        w = Workspace(c)
        self.addCleanup(w.close)
        w.get((8, 8, 3))
        w.phase("close", NS(should_prepare=True, stage="lift", start_at_ns=0))
        w.next.future.result(timeout=3)
        c._phase_seq += 1
        return w, m

    def test_stale_ticket(self):
        w, m = self.workspace()
        w.c.read_versions["target"] = 2
        w.phase("lift", None)
        self.assertIsNone(w.get((8, 8, 3)))
        self.assertEqual((m.activated, m.released), (0, 1))

    def test_failed_prefetch_falls_back(self):
        w, m = self.workspace()
        w.next.future = Future()
        w.next.future.set_exception(MemoryError())
        w.phase("lift", None)
        self.assertIsNone(w.get((8, 8, 3)))
        self.assertTrue(w.disabled)
        self.assertEqual(m.released, 1)
