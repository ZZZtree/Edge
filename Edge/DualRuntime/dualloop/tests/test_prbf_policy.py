"""Pure-Python checks for the model-agnostic PRBF policy modules.

Run from the Edge repository with:
    PYTHONPATH=Runtime/portable python -m unittest discover -s Runtime/portable/dualloop/tests
These tests do not need MuJoCo, a model, or a GPU.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from dualloop.body_shadow import BodyShadow
from dualloop.body_gate import BodyGate, LeaseManager, SkillRequirement
from dualloop.contracts import (
    Admission,
    PRBFFlags,
    RequestSpec,
    StateSnapshot,
)
from dualloop.forecast import ForecastConfig, ReservationManager, StageForecaster
from dualloop.perception_gate import (
    PerceptionGate,
    PerceptionGateConfig,
    PerceptionObservation,
)
from dualloop.perception_shadow import PerceptionShadow
from dualloop.router import BackendProfile, Router, RoutedPlanner, RoutingError
from dualloop.telemetry import Telemetry
from dualloop.prbf import PolicyRuntime
from dualloop import bench_policy


MS = 1_000_000


def obs(seq: int, sim_ms: int, *, pos: tuple[float, ...] = (0.0, 0.0)) -> PerceptionObservation:
    return PerceptionObservation(
        frame_id=str(seq),
        seq=seq,
        sim_time_ns=sim_ms * MS,
        pose_rev=1,
        brightness=80.0,
        depth_valid_ratio=0.95,
        depth_residual_m=0.001,
        position=pos,
    )


class PerceptionGateTests(unittest.TestCase):
    def test_cold_full_then_reuse_after_three_stable_frames(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        first = obs(0, 0)
        self.assertEqual(gate.evaluate(first).action, "recompute")
        gate.record_full(first)
        for seq in (1, 2):
            decision = gate.evaluate(obs(seq, seq * 10))
            self.assertEqual(decision.action, "recompute")
            self.assertFalse(decision.would_reuse)
        decision = gate.evaluate(obs(3, 30))
        self.assertEqual(decision.action, "reuse")
        self.assertTrue(decision.would_reuse)
        self.assertEqual(decision.stable_frames, 3)
        self.assertEqual(gate.anchor, first)

    def test_full_calibration_passes_do_not_restart_warmup(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        gate.record_full(obs(0, 0))
        # During the three-frame warmup the caller full-detects each frame.
        # Recording those full results must not restart the stability count.
        for seq in (1, 2):
            self.assertEqual(gate.evaluate(obs(seq, seq * 10)).action, "recompute")
            gate.record_full(obs(seq, seq * 10))
        third = gate.evaluate(obs(3, 30))
        self.assertEqual(third.action, "reuse")
        self.assertEqual(third.stable_frames, 3)
        self.assertEqual(gate.anchor.frame_id, "2")

    def test_mandatory_phase_and_explicit_fresh_force_recompute(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        first = obs(0, 0)
        gate.record_full(first)
        for seq in (1, 2, 3):
            gate.evaluate(obs(seq, seq * 10))
        self.assertEqual(gate.evaluate(obs(4, 40), phase="descend").action, "recompute")
        self.assertEqual(gate.evaluate(obs(5, 50), required_fresh=True).action, "recompute")

    def test_anchor_and_trusted_history_detect_cumulative_slow_drift(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        gate.record_full(obs(0, 0, pos=(0.0, 0.0)))
        for seq in (1, 2):
            self.assertEqual(
                gate.evaluate(obs(seq, seq * 10, pos=(seq * 0.001, 0.0))).action,
                "recompute",
            )
        # Third stable frame would reuse, including the small 1 mm per-frame step.
        d3 = gate.evaluate(obs(3, 30, pos=(0.003, 0.0)))
        self.assertEqual(d3.action, "reuse")
        # The next 1 mm step is still small versus the previous frame, but
        # cumulative displacement versus the full anchor crosses the limit.
        d4 = gate.evaluate(obs(4, 40, pos=(0.0041, 0.0)))
        self.assertEqual(d4.action, "recompute")
        self.assertIn("anchor", d4.reason)
        self.assertEqual(gate.anchor.frame_id, "0")

    def test_trusted_state_is_not_replaced_by_reuse(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        first = obs(0, 0)
        gate.record_full(first)
        trusted = obs(99, 0, pos=(0.002, 0.0))
        gate.set_trusted(trusted)
        for seq in (1, 2, 3):
            gate.evaluate(obs(seq, seq * 10))
        decision = gate.evaluate(obs(4, 40, pos=(0.0021, 0.0)))
        # relative to the full anchor this is only 2.1 mm, but relative to
        # trusted history it exceeds 0.004 m after one more step.
        self.assertEqual(decision.action, "reuse")
        decision = gate.evaluate(obs(5, 50, pos=(0.0042, 0.0)))
        self.assertEqual(decision.action, "recompute")

    def test_shadow_logs_would_reuse_without_skipping(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig(), shadow=True)
        gate.record_full(obs(0, 0))
        for seq in (1, 2, 3):
            decision = gate.evaluate(obs(seq, seq * 10))
            self.assertEqual(decision.action, "recompute")
        self.assertTrue(decision.would_reuse)
        self.assertTrue(decision.reason.startswith("shadow:"))

    def test_pose_change_and_bad_depth_invalidate(self) -> None:
        gate = PerceptionGate(PerceptionGateConfig())
        gate.record_full(obs(0, 0))
        for seq in (1, 2, 3):
            gate.evaluate(obs(seq, seq * 10))
        pose_change = PerceptionObservation(
            frame_id="4",
            seq=4,
            sim_time_ns=40 * MS,
            pose_rev=2,
            brightness=80.0,
            depth_valid_ratio=0.95,
            depth_residual_m=0.001,
            position=(0.0, 0.0),
        )
        self.assertEqual(gate.evaluate(pose_change).action, "recompute")
        low_depth = PerceptionObservation(
            frame_id="5",
            seq=5,
            sim_time_ns=50 * MS,
            pose_rev=1,
            brightness=80.0,
            depth_valid_ratio=0.2,
            depth_residual_m=0.001,
            position=(0.0, 0.0),
        )
        self.assertEqual(gate.evaluate(low_depth).action, "recompute")

    def test_shadow_adapter_keeps_full_detect_and_counts_would_reuse(self) -> None:
        import numpy as np

        class Data:
            time = 0.0

        class World:
            d = Data()
            seed = 1
            anchor = (0.0, 0.0, 0.0)

            def capture(self, data):
                frame = (np.zeros((8, 8, 3), np.uint8), np.ones((8, 8), np.float32))
                return [frame, frame, frame]

        gate = PerceptionGate(PerceptionGateConfig(), shadow=True)
        calls = []

        def detect(frames, seed, **kw):
            calls.append((seed, kw))
            return {"xyz": [0.0, 0.0, 0.0], "width": 10, "yaw": 0}

        world = World()
        shadow = PerceptionShadow(world, gate, detect_fn=detect)
        shadow.record_initial(world.capture(None))
        for i in range(1, 5):
            world.d.time = i * 0.01
            obs = shadow.observe(world.d)
            self.assertEqual(obs["xyz"], [0.0, 0.0, 0.0])
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0][1]["x_limit"], 0.255)
        self.assertEqual(shadow.counts["frames"], 5)
        self.assertGreaterEqual(shadow.counts["would_reuse"], 1)

    def test_shadow_pre_segment_evidence_is_consumed_once(self) -> None:
        import numpy as np

        class Data:
            time = 0.0

        class World:
            d = Data()
            seed = 1
            anchor = None

            def capture(self, data):
                frame = (np.zeros((8, 8, 3), np.uint8), np.ones((8, 8), np.float32))
                return [frame, frame, frame]

        gate = PerceptionGate(PerceptionGateConfig(), shadow=True)
        shadow = PerceptionShadow(
            World(), gate, detect_fn=lambda frames, seed, **kw: {"xyz": [0, 0, 0]}
        )
        frames = World().capture(None)
        shadow.pre_segment(frames)
        self.assertEqual(shadow.counts["frames"], 1)
        shadow.record_initial(frames)
        self.assertEqual(shadow.counts["frames"], 1)
        self.assertIsNotNone(gate.anchor)

    def test_non_shadow_reuse_skips_detect_after_three_stable_frames(self) -> None:
        import numpy as np

        class Data:
            time = 0.0

        class World:
            d = Data()
            seed = 1
            anchor = None

            def capture(self, data):
                frame = (np.zeros((8, 8, 3), np.uint8), np.ones((8, 8), np.float32))
                return [frame, frame, frame]

        gate = PerceptionGate(PerceptionGateConfig(), shadow=False)
        calls = []

        def detect(frames, seed, **kw):
            calls.append(seed)
            return {"xyz": [0.0, 0.0, 0.0], "width": 10, "yaw": 0}

        world = World()
        shadow = PerceptionShadow(world, gate, detect_fn=detect)
        initial = world.capture(None)
        shadow.record_initial(initial, {"xyz": [9.0, 9.0, 9.0], "width": 9, "yaw": 0})
        cached_obs = None
        for i in range(1, 4):
            world.d.time = i * 0.01
            frames = world.capture(None)
            override = shadow.pre_segment(frames)
            if i < 3:
                self.assertIsNone(override)
            else:
                self.assertIsNotNone(override)
            cached_obs = shadow.observe(world.d)
        self.assertEqual(len(calls), 2)
        self.assertEqual(cached_obs["width"], 10)


def make_state(**kw) -> StateSnapshot:
    defaults = {"read_versions": {"target": 7},
                "preconditions": {"fresh:camera": True, "target_visible": True}}
    supplied = kw.pop("preconditions", None)
    if supplied is not None:
        defaults["preconditions"] = supplied
    return StateSnapshot(
        task_id="task",
        revision=3,
        world_id="world",
        branch_id="main",
        phase="approach",
        phase_seq=2,
        **defaults,
        **kw,
    )


class BodyGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.leases = LeaseManager()
        self.gate = BodyGate(
            {
                "pick": SkillRequirement(
                    "pick",
                    resources=("r:arm", "r:hand", "zone:pick"),
                    fresh_sensors=("camera",),
                    required=(("target_visible", True),),
                )
            },
            leases=self.leases,
        )
        self.request = RequestSpec(
            "req-1", "pick", read_versions={"target": 7}
        )

    def test_allow_and_commit(self) -> None:
        decision = self.gate.acquire(self.request, make_state(), now_ns=1000, ttl_ns=1000)
        self.assertEqual(decision.kind, Admission.ALLOW)
        self.assertEqual(decision.lease_id, "req-1")
        self.assertEqual(self.gate.commit(self.request, make_state(), now_ns=1200).kind, Admission.ALLOW)
        self.assertTrue(self.gate.release("req-1"))
        self.assertEqual(self.leases.snapshot()["owners"], {})

    def test_resource_conflict_is_wait_and_all_or_nothing(self) -> None:
        self.leases.acquire_all("other", ("zone:pick",), now_ns=1000)
        decision = self.gate.acquire(self.request, make_state(), now_ns=1100)
        self.assertEqual(decision.kind, Admission.WAIT)
        self.assertEqual(decision.blocking_resource, "zone:pick")
        self.assertEqual(self.leases.snapshot()["owners"], {"zone:pick": "other"})

    def test_missing_sensor_reexplains_and_precondition_plan_only(self) -> None:
        state = make_state(preconditions={"fresh:camera": False, "target_visible": True})
        self.assertEqual(
            self.gate.check(self.request, state).kind, Admission.REOBSERVE
        )
        state = make_state(preconditions={"fresh:camera": True, "target_visible": False})
        self.assertEqual(
            self.gate.check(self.request, state).kind, Admission.PLAN_ONLY
        )

    def test_read_version_mismatch_requires_reobserve(self) -> None:
        req = RequestSpec("req-1", "pick", read_versions={"target": 8})
        self.assertEqual(
            self.gate.check(req, make_state()).kind, Admission.REOBSERVE
        )

    def test_expiry_is_pending_release_and_blocks_other_holder(self) -> None:
        self.assertEqual(
            self.gate.acquire(self.request, make_state(), now_ns=1000, ttl_ns=100).kind,
            Admission.ALLOW,
        )
        self.assertEqual(
            self.gate.commit(self.request, make_state(), now_ns=1150).reason,
            "lease_expired",
        )
        decision = self.gate.acquire(
            RequestSpec("req-2", "pick", read_versions={"target": 7}),
            make_state(),
            now_ns=1200,
        )
        self.assertEqual(decision.kind, Admission.WAIT)
        self.assertTrue(self.gate.release("req-1", confirm=False))
        self.assertEqual(self.leases.snapshot()["owners"]["r:arm"], "req-1")
        self.assertTrue(self.gate.release("req-1", confirm=True))
        self.assertNotIn("r:arm", self.leases.snapshot()["owners"])

    def test_body_shadow_reports_wait_for_held_resource(self) -> None:
        leases = LeaseManager()
        leases.acquire_all("other", ("r:arm",), now_ns=1)
        gate = BodyGate({}, leases=leases)
        state = SimpleNamespace(
            observed=(0.1, 0.2, 0.3, 20, 0),
            revision=1,
            phase="approach",
            stamp=1.0,
        )
        control = SimpleNamespace(
            id=7,
            until=100.0,
            e=SimpleNamespace(state=state),
        )
        request = SimpleNamespace(
            id="r1",
            skill="approach",
            side="r",
            resources=("r:arm", "r:hand"),
        )
        sink = Telemetry()
        shadow = BodyShadow(SimpleNamespace(i=5), gate, control, telemetry=sink)
        decision = shadow.on_plan(request)
        self.assertEqual(decision.kind, Admission.WAIT)
        self.assertEqual(decision.blocking_resource, "r:arm")
        self.assertEqual(shadow.counts["wait"], 1)
        events = [e for e in sink.snapshot() if e["event"] == "body_shadow"]
        self.assertEqual(events[-1]["decision"], "WAIT")
        self.assertEqual(events[-1]["blocking_resource"], "r:arm")
        shadow.close()
        sink.close()

    def test_independent_hands_share_no_resource(self) -> None:
        gate = BodyGate(
            {
                "lh": SkillRequirement("lh", resources=("l:arm", "l:hand", "object:cup")),
                "rh": SkillRequirement("rh", resources=("r:arm", "r:hand", "object:box")),
            }
        )
        left = RequestSpec("left", "lh")
        right = RequestSpec("right", "rh")
        self.assertEqual(gate.acquire(left, make_state(), now_ns=10).kind, Admission.ALLOW)
        self.assertEqual(gate.acquire(right, make_state(), now_ns=11).kind, Admission.ALLOW)
        owners = gate.leases.snapshot()["owners"]
        self.assertEqual(owners["l:arm"], "left")
        self.assertEqual(owners["r:arm"], "right")

    def test_shared_zone_blocks_other_hand(self) -> None:
        gate = BodyGate(
            {
                "lp": SkillRequirement("lp", resources=("l:arm", "zone:shared")),
                "rp": SkillRequirement("rp", resources=("r:arm", "zone:shared")),
            }
        )
        left = RequestSpec("left", "lp")
        right = RequestSpec("right", "rp")
        self.assertEqual(gate.acquire(left, make_state(), now_ns=10).kind, Admission.ALLOW)
        decision = gate.acquire(right, make_state(), now_ns=11)
        self.assertEqual(decision.kind, Admission.WAIT)
        self.assertEqual(decision.blocking_resource, "zone:shared")
        self.assertTrue(gate.release("left"))
        self.assertEqual(gate.acquire(right, make_state(), now_ns=12).kind, Admission.ALLOW)

    def test_same_object_cannot_be_acquired_twice(self) -> None:
        gate = BodyGate(
            {"pick": SkillRequirement("pick", resources=("object:cup",))}
        )
        first = RequestSpec("first", "pick")
        second = RequestSpec("second", "pick")
        self.assertEqual(gate.acquire(first, make_state(), now_ns=10).kind, Admission.ALLOW)
        decision = gate.acquire(second, make_state(), now_ns=11)
        self.assertEqual(decision.kind, Admission.WAIT)
        self.assertEqual(decision.blocking_resource, "object:cup")


def profiles():
    return {
        "cache": BackendProfile("cache", "cache", ("present",), quality=0.99, latency_p95_ms=1),
        "geometry": BackendProfile(
            "geometry", "geometry", ("present", "pose"), quality=0.95, latency_p95_ms=4
        ),
        "light": BackendProfile(
            "light", "light", ("present", "pose", "semantic"), quality=0.90, latency_p95_ms=10
        ),
        "big": BackendProfile(
            "big", "large", ("present", "pose", "semantic", "new_task"),
            quality=0.99, latency_p95_ms=300, queue_p95_ms=20,
            resident=False, cold_start_ms=50,
        ),
    }


class RouterTests(unittest.TestCase):
    def test_tier_order_and_cost_aware_choice(self) -> None:
        r = Router(profiles())
        d = r.choose(RequestSpec("1", "present", min_quality=0.9))
        self.assertEqual(d.backend, "cache")
        d = r.choose(RequestSpec("2", "pose", min_quality=0.9))
        self.assertEqual(d.backend, "geometry")
        d = r.choose(RequestSpec("3", "semantic", min_quality=0.9))
        self.assertEqual(d.backend, "light")

    def test_direct_large_path_for_complex_task(self) -> None:
        r = Router(profiles())
        d = r.choose(RequestSpec("4", "new_task", direct_large=True))
        self.assertEqual(d.backend, "big")
        self.assertEqual(d.reason, "direct_large")

    def test_quality_deadline_and_unavailable_are_recorded(self) -> None:
        p = profiles()
        p["light"] = BackendProfile("off", "light", ("semantic",), available=False)
        p["big"] = BackendProfile(
            "slow", "large", ("semantic",), quality=0.99,
            latency_p95_ms=1000, available=True,
        )
        r = Router(p)
        d = r.choose(RequestSpec("5", "semantic", min_quality=0.95))
        self.assertEqual(d.backend, "slow")
        reasons = dict(d.rejected)
        self.assertEqual(reasons["off"], "unavailable")
        d = r.choose(
            RequestSpec("6", "semantic", min_quality=0.0, deadline_ns=500 * MS),
            now_ns=0,
        )
        self.assertIsNone(d.backend)
        self.assertEqual(dict(d.rejected)["slow"], "deadline")

    def test_routed_planner_dispatches_by_tier_and_records_route(self) -> None:
        profiles_ = profiles()
        called = []
        backends = {
            name: (lambda req, name=name: called.append(name) or name)
            for name in profiles_
        }
        sink = Telemetry()
        planner = RoutedPlanner(
            Router(profiles_),
            backends,
            kind=lambda req: req["kind"],
            direct_large=lambda req: req.get("direct_large", False),
            telemetry=sink,
        )
        self.assertEqual(planner({"kind": "pose"}), "geometry")
        self.assertEqual(planner({"kind": "pose", "direct_large": True}), "big")
        self.assertEqual(called, ["geometry", "big"])
        routes = [e for e in sink.snapshot() if e["event"] == "route"]
        self.assertEqual([r["backend"] for r in routes], ["geometry", "big"])
        sink.close()

    def test_routed_planner_raises_explicitly_without_backend(self) -> None:
        planner = RoutedPlanner(Router({}), {}, kind="plan")
        with self.assertRaises(RoutingError):
            planner({"text": "x"})


class ForecastTests(unittest.TestCase):
    def test_f0_f1_and_f2_formula(self) -> None:
        cfg = ForecastConfig(
            guard_ns=1 * MS,
            warmup_samples=3,
            fixed_offsets_ns={"descend": 2 * MS},
        )
        f = StageForecaster(cfg)
        phase_start = 100 * MS
        now = 104 * MS
        self.assertFalse(
            f.predict(
                "approach", "descend",
                phase_started_ns=phase_start, now_ns=now, mode=0,
            ).should_prepare
        )
        fixed = f.predict(
            "approach", "descend",
            phase_started_ns=phase_start, now_ns=now, mode=1,
        )
        self.assertTrue(fixed.should_prepare)
        # The fixed instant (102 ms) is already past; a new reservation is
        # not backdated, so it starts at now (104 ms).
        self.assertEqual(fixed.start_at_ns, now)
        # F2 without enough samples falls back to F1.
        fallback = f.predict(
            "approach", "descend",
            phase_started_ns=phase_start, now_ns=now, mode=2,
        )
        self.assertEqual(fallback.start_at_ns, fixed.start_at_ns)
        self.assertEqual(fallback.fallback_from, 1)
        for _ in range(3):
            f.observe_stage("approach", 10 * MS)
            f.observe_queue(1 * MS, stage="descend")
            f.observe_setup(2 * MS, stage="descend")
        adaptive = f.predict(
            "approach", "descend",
            phase_started_ns=phase_start, now_ns=now, mode=2,
        )
        self.assertEqual(adaptive.remaining_ns, 6 * MS)
        self.assertEqual(adaptive.queue_ns, 1 * MS)
        self.assertEqual(adaptive.setup_ns, 2 * MS)
        self.assertEqual(adaptive.start_at_ns, now + 2 * MS)

    def test_f2_missing_fixed_has_no_attempt(self) -> None:
        f = StageForecaster(ForecastConfig(fixed_offsets_ns={}))
        plan = f.predict(
            "approach", "descend", phase_started_ns=0, now_ns=0, mode=2
        )
        self.assertFalse(plan.should_prepare)
        self.assertIn("insufficient_samples", plan.reason)

    def test_reservation_idempotency_lifecycle_and_expiry(self) -> None:
        from dualloop.contracts import ReservationKey

        state = StateSnapshot("task", 1, "world", "main", "approach", 2)
        request = RequestSpec("r", "plan", read_versions={})
        key = ReservationKey("world", "main", "task", 1, 2, (), "workspace")
        manager = ReservationManager()
        first = manager.reserve(key, now_ns=100, ttl_ns=50, bytes=1024)
        second = manager.reserve(key, now_ns=110, ttl_ns=50)
        self.assertIs(first, second)
        self.assertTrue(manager.activate(key, now_ns=120))
        self.assertTrue(manager.release(key, now_ns=130))
        self.assertFalse(manager.activate(key, now_ns=140))
        self.assertEqual(manager.snapshot()["released"], 1)
        expired = manager.reserve(key, now_ns=200, ttl_ns=10)
        self.assertFalse(manager.activate(key, now_ns=211))
        self.assertEqual(expired.state, "expired")
        self.assertEqual(manager.snapshot()["expired"], 1)
        # A version change invalidates a live reservation.
        manager.reserve(key, now_ns=300, ttl_ns=100)
        stale = StateSnapshot("task", 2, "world", "main", "approach", 3)
        self.assertEqual(manager.invalidate_stale(stale, request, now_ns=310), 1)
        self.assertEqual(manager.snapshot()["invalidated"], 1)


class ContractsAndTelemetryTests(unittest.TestCase):
    def test_flags_default_off_and_cli_parse(self) -> None:
        off = PRBFFlags()
        self.assertFalse(off.any_enabled)
        f = PRBFFlags.from_cli("P,B,R", "fixed")
        self.assertTrue(f.perception and f.body and f.router)
        self.assertEqual(f.forecast, 1)
        self.assertTrue(f.shadow)
        with self.assertRaises(ValueError):
            PRBFFlags.from_cli("Z", "off")

    def test_policy_runtime_is_off_by_default(self) -> None:
        runtime = PolicyRuntime.build()
        self.assertIsNone(runtime.perception)
        self.assertIsNone(runtime.body)
        self.assertIsNone(runtime.router)
        self.assertIsNone(runtime.forecaster)
        self.assertIsNone(runtime.reservations)
        self.assertFalse(runtime.flags.any_enabled)
        enabled = PolicyRuntime.build(
            PRBFFlags(perception=True, body=True, router=True, forecast=2)
        )
        self.assertIsNotNone(enabled.perception)
        self.assertIsNotNone(enabled.body)
        self.assertIsNotNone(enabled.router)
        self.assertIsNotNone(enabled.forecaster)
        self.assertIsNotNone(enabled.reservations)

    def test_ablation_groups_cover_a0_to_a8(self) -> None:
        self.assertEqual(bench_policy.group_flags("A0"), ("none", "off"))
        self.assertEqual(bench_policy.group_flags("A1"), ("P", "off"))
        self.assertEqual(bench_policy.group_flags("A2"), ("B", "off"))
        self.assertEqual(bench_policy.group_flags("A3"), ("R", "off"))
        self.assertEqual(bench_policy.group_flags("A4"), ("none", "adaptive"))
        self.assertEqual(bench_policy.group_flags("A5"), ("P,B,R", "off"))
        self.assertEqual(bench_policy.group_flags("A6"), ("P,B,R", "fixed"))
        self.assertEqual(bench_policy.group_flags("A7"), ("P,B,R", "adaptive"))
        for missing in ("P", "B", "R"):
            flags, forecast = bench_policy.group_flags("A8-no-" + missing)
            self.assertNotIn(missing, flags.split(","))
            self.assertEqual(forecast, "adaptive")

    def test_telemetry_jsonl_and_overhead(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "events.jsonl"
            with Telemetry(path) as t:
                t.emit("policy", name="p")
                with t.span("p"):
                    pass
            rows = [json.loads(line) for line in path.read_text("utf8").splitlines()]
            self.assertEqual(rows[0]["event"], "policy")
            self.assertIn("elapsed_ns", rows[1])
            self.assertEqual(t.overhead.starts, 1)


if __name__ == "__main__":
    unittest.main()
