import unittest, tempfile
from pathlib import Path
from dualloop.journey import Journal
from dualloop.experience import Memory
from graphlib import CycleError


class DurableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "jobs.db"
        self.j = Journal(self.path)
        self.addCleanup(self.j.close)
        self.spec = {"a": {}, "b": {"deps": ["a"]}, "c": {"deps": ["b"]}, "other": {}}
        self.j.plan("t", 0, self.spec)

    def complete(self, k):
        r, _ = self.j.ready("t")
        t = self.j.start("t", r, k)
        self.j.finish("t", t, k, True, {"verified": True})

    def test_replan(self):
        for k in ["a", "b", "c", "other"]:
            self.complete(k)
        self.spec["b"]["goal"] = "changed"
        self.j.plan("t", 9, self.spec)
        self.assertEqual(self.j.ready("t")[1], ["b"])
        self.complete("b")
        self.assertEqual(self.j.ready("t")[1], ["c"])

    def test_fencing(self):
        t = self.j.start("t", 1, "a")
        with self.assertRaises(RuntimeError):
            self.j.plan("t", t, self.spec)
        self.j.reconcile("t", t, lambda k, n: None)
        self.assertFalse(self.j.ready("t")[1])
        with self.assertRaises(RuntimeError):
            self.j.finish("t", t, "a", True, "late")
        self.j.reconcile("t", t + 1, lambda k, n: True)
        self.assertIn("b", self.j.ready("t")[1])

    def test_budget(self):
        for i in range(2):
            r, _ = self.j.ready("t")
            self.j.finish("t", self.j.start("t", r, "a"), "a", False, "failed")
            self.j.reconcile("t", r + 2, lambda k, n: False)
        self.assertNotIn("a", self.j.ready("t")[1])

    def test_cycle_and_evidence(self):
        with self.assertRaises(CycleError):
            self.j.plan("t", 1, {"x": {"deps": ["x"]}})
        t = self.j.start("t", 1, "a")
        with self.assertRaises(ValueError):
            self.j.finish("t", t, "a", True, None)
        self.assertEqual(self.j.load("t")[0], t)

    def test_persistence(self):
        self.complete("a")
        j = Journal(self.path)
        self.addCleanup(j.close)
        self.assertEqual(j.ready("t")[0], 3)
        self.assertNotIn("a", j.ready("t")[1])
        self.assertEqual(len(j.events("t")), 3)

    def test_versioning(self):
        m = Memory(self.path, "w")
        c = ["A", "持", 32, 90, 40]
        x = ((0,) * 6, True)
        y = ((30,) * 6, True)
        for t in range(3):
            m.add(c, x, "ok", 10 + t, True)
        v = m.freeze()
        m.add(c, y, "ok", 100, True)
        self.assertEqual(m.rank(c, [y, x], v), ([x, y], 12))
        self.assertEqual(m.neighbors(c), [])
        base = {i: dict(ok=True, attempts=2) for i in (1, 2)}
        good = {i: dict(ok=True, attempts=1) for i in (1, 2)}
        self.assertEqual(m.evaluate(v, base, good), "promote")
        self.assertEqual(len(m.neighbors(c)), 3)
        self.assertFalse(Memory(self.path, "other").neighbors(c))
        good[1]["ok"] = False
        self.assertEqual(m.evaluate(v, base, good, True), "rollback")
        self.assertFalse(m.neighbors(c))
        self.assertEqual(m.evaluate(m.freeze(), base, good), "reject")

    def test_incomplete_pairs(self):
        m = Memory(self.path, "w")
        with self.assertRaises(ValueError):
            m.evaluate(m.freeze(), {1: {}, 2: {}}, {1: {}})
