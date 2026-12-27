import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
from dualloop.object_events import ObjectEvents, parse


class Events(unittest.TestCase):
    names = {1: ("蓝方块",), 2: ("绿色罐",), 3: ("短柱",)}

    def setUp(self):
        self.spec = {
            "1": dict(target=1, goal="盘"),
            "2": dict(target=2, goal="盒", deps=["1"]),
            "3": dict(target=3, goal="持"),
        }
        self.t = ObjectEvents(self.spec, True)
        self.b = NS(
            i=1,
            d=NS(time=0, qpos=Mock(), cam_xpos=Mock(), cam_xmat=Mock()),
            seed=1,
            capture=Mock(),
            initial_time=-1,
            vision="raw",
        )
        self.detect = Mock(return_value={"flat": True})

    def test_prompt(self):
        seq, deps = parse(
            "请把蓝方块放到托盘上，然后把绿色罐放入盒子，短柱抬升10厘米并保持",
            self.names,
        )
        self.assertEqual(seq, [(1, "盘"), (2, "盒"), (3, "持")])
        self.assertEqual(deps, {1: [], 2: [1], 3: []})
        for bad in (
            "不要把蓝方块放到托盘上",
            "蓝方块放进盒子，然后",
            "蓝方块放入盒子，蓝方块放到托盘上",
            "把未知放入盒子",
        ):
            with self.assertRaises(ValueError):
                parse(bad, self.names)

    def test_failed_dependency(self):
        self.assertEqual(self.t.feedback(1, False), 3)
        self.assertEqual(self.t.failed, {"1", "2"})
        self.assertEqual(self.t.links, {})

    def test_single_use(self):
        self.t.observe(self.b, 0, self.detect, True)
        self.assertFalse(self.t.links)
        self.t.observe(self.b, 0, self.detect)
        self.t.observe(self.b, 0, self.detect)
        self.assertEqual(self.detect.call_count, 2)
        self.assertEqual(self.t.feedback(1, True), 2)
        self.assertEqual(self.t.links, {1: "盘"})
        self.assertFalse(self.t.subscriptions)

    def test_scene_changes(self):
        self.t.feedback(1, True)
        self.t.subscribe(2)
        self.assertFalse(self.t.changed(999))
        self.assertTrue(self.t.changed("盘"))
        self.assertFalse(self.t.links)
        self.t.subscribe(2)
        self.assertTrue(self.t.changed(999, hazard=True))
        self.assertFalse(self.t.subscriptions)

    def test_stale(self):
        for change in (
            "time",
            "camera",
            "revision",
            "ttl",
            "external",
            "target",
            "pose",
        ):
            t = ObjectEvents(self.spec, True)
            self.detect.reset_mock()
            t.observe(self.b, 0, self.detect, True)
            if change == "time":
                self.b.d.time += 1
            if change == "camera":
                self.b.d.cam_xmat = Mock()
            if change == "pose":
                self.b.d.qpos = Mock()
            if change == "target":
                self.b.i = 2
            if change == "ttl":
                t.ttl = 0
            if change == "external":
                t.invalidate("external")
            t.observe(self.b, int(change == "revision"), self.detect)
            self.assertEqual(self.detect.call_count, 2, change)

    def test_cancel_during_capture(self):
        ctl = NS(rev=1, e=NS(state=NS(revision=1), closed=False, policy=None))

        def changed(*args):
            ctl.e.state.revision += 1
            return {"flat": True}

        self.t.after(ctl, {"ok": True}, self.b, changed)
        self.assertIsNone(self.t.cache)
        self.assertFalse(self.t.subscriptions)
        self.assertEqual((self.b.i, self.b.initial_time), (1, -1))

    def test_failure_during_capture(self):
        ctl = NS(rev=0, e=NS(state=NS(revision=0), closed=False, policy=None))
        with self.assertRaises(RuntimeError):
            self.t.after(ctl, {"ok": True}, self.b, Mock(side_effect=RuntimeError))
        self.assertEqual((self.b.i, self.b.initial_time), (1, -1))
        self.assertIsNone(self.t.cache)
