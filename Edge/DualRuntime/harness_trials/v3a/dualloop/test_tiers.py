import unittest
from .tiers import Pool, Epoch, clock
from .tierplan import PlanRoute
from .skills import registry
from dataclasses import replace
from threading import Event


class TestPool(unittest.TestCase):
    def setUp(self):
        self.c = Epoch("w", "b", "t", 0, 1, (("obj", 1),))
        self.p = Pool(10)
        self.p.bind(self.c)

    def tearDown(self):
        self.p.close()

    def test_pins(self):
        with self.p.lease(self.c, "a", 7, object):
            self.assertFalse(self.p.reserve(self.c, "b", 4, object))
            with self.assertRaises(MemoryError):
                with self.p.lease(self.c, "b", 4, object):
                    pass
            self.assertFalse(self.p.trim(0))
        self.assertTrue(self.p.trim(0))

    def test_revision(self):
        self.p.reserve(self.c, "a", 1, object, clock() + 10**10)
        self.p.bind(replace(self.c, revision=1))
        self.assertIsNone(self.p.ticket)
        with self.assertRaises(RuntimeError):
            with self.p.lease(self.c, "a", 1, object):
                pass

    def test_branch_change(self):
        ready = Event()
        self.p.reserve(self.c, "a", 2, ready.set)
        self.assertTrue(ready.wait(2))
        self.p.bind(replace(self.c, branch="new"))
        self.assertEqual(self.p.used, 0)

    def test_worker_failure(self):
        self.p.reserve(self.c, "bad", 2, lambda: 1 / 0)
        with self.p.lease(self.c, "bad", 2, lambda: 42) as x:
            self.assertEqual(x, 42)

    def test_reuse(self):
        with self.p.lease(self.c, "a", 2, lambda: 42):
            pass
        with self.p.lease(self.c, "a", 2, lambda: 1 / 0) as x:
            self.assertEqual(x, 42)

    def test_evict(self):
        self.p.bind(self.c, ["b"])
        for key in "abc":
            with self.p.lease(self.c, key, 5, object):
                pass
        self.assertEqual(set(self.p.entries), {"b", "c"})

    def test_check(self):
        def fail():
            raise TimeoutError()

        r = PlanRoute(lambda _: "近降握升持", registry(), "v")
        with self.assertRaises(TimeoutError):
            r.propose(self.c, "保持", 33, fail)
        self.assertFalse(r.memo)

    def test_cache_key(self):
        r = PlanRoute(lambda _: "近降握升持", registry(), "v")
        check = lambda: None

        def get(ctx, repair=False):
            return r.propose(ctx, "保持", 33, check, repair=repair)

        _, code, key = get(self.c)
        with self.assertRaises(ValueError):
            r.confirm(key, code, "右", check)
        self.assertFalse(r.memo)
        r.confirm(key, code, "持", check)
        self.assertEqual(get(self.c)[0], "memo")
        self.assertEqual(get(self.c, True)[0], "model")
        for change in [
            dict(world="2"),
            dict(branch="b2"),
            dict(revision=2),
            dict(reads=(("obj", 2),)),
        ]:
            self.assertEqual(get(replace(self.c, **change))[0], "model")
