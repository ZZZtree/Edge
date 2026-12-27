"""Exercise the optional Engine telemetry sink without MuJoCo imports."""

from __future__ import annotations

import sys
import time
import types
import unittest
from dataclasses import dataclass
from typing import Any


def _install_motion_stub() -> None:
    if "dualloop.engine" in sys.modules:
        return
    motion = types.ModuleType("motion")
    runtime = types.ModuleType("motion.runtime")

    @dataclass(frozen=True)
    class Request:
        id: str
        skill: str
        side: str
        target: tuple
        deps: tuple = ()
        priority: int = 0
        resources: tuple = ()
        deadline: float = float("inf")

    runtime.Request = Request
    motion.runtime = runtime
    sys.modules["motion"] = motion
    sys.modules["motion.runtime"] = runtime


class EngineTelemetryTests(unittest.TestCase):
    def test_default_none_and_optional_sink(self) -> None:
        _install_motion_stub()
        from dualloop.engine import Engine, Order
        from dualloop.telemetry import Telemetry

        brain = lambda req: "观"
        execute = lambda c: {"ok": True, "stage": "done"}
        baseline = Engine(brain, execute)
        baseline_future = baseline.submit(Order(1, "x", 10, "观"))
        self.assertEqual(baseline_future.result(5)["status"], "done")
        baseline.close()

        sink = Telemetry()
        engine = Engine(brain, execute, telemetry=sink)
        future = engine.submit(Order(1, "x", 10, "观"))
        result = future.result(5)
        self.assertEqual(result["status"], "done")
        events = sink.snapshot()
        self.assertTrue(any(e.get("event") == "engine" for e in events))
        self.assertTrue(
            any(e.get("scheduler_event") == "submit" for e in events)
        )
        engine.close()
        sink.close()

    def test_optional_policy_observes_stage_durations(self) -> None:
        _install_motion_stub()
        from dualloop.contracts import PRBFFlags
        from dualloop.engine import Engine, Order
        from dualloop.forecast import ForecastConfig, StageForecaster
        from dualloop.telemetry import Telemetry

        class Policy:
            flags = PRBFFlags(forecast=2)
            forecaster = StageForecaster(
                ForecastConfig(next_stage={"approach": "descend"})
            )

        def execute(c):
            c.phase("approach")
            time.sleep(0.001)
            c.phase("descend")
            time.sleep(0.001)
            return {"ok": True, "stage": "done"}

        sink = Telemetry()
        engine = Engine(lambda req: "观", execute, telemetry=sink, policy=Policy())
        future = engine.submit(Order(1, "x", 10, "观"))
        self.assertEqual(future.result(5)["status"], "done")
        engine.close()
        seen = Policy.forecaster.stage_ns
        self.assertIn("starting", seen)
        self.assertIn("approach", seen)
        self.assertTrue(all(v >= 0 for values in seen.values() for v in values))
        previews = [e for e in sink.snapshot()
                    if e.get("scheduler_event") == "forecast_preview"]
        self.assertEqual(len(previews), 1)  # approach->descend
        self.assertEqual(previews[0]["next"], "descend")
        self.assertEqual(previews[0]["plan"]["source_stage"], "approach")
        sink.close()

    def test_prediction_failure_preserves_execution(self):
        _install_motion_stub()
        from dualloop.contracts import PRBFFlags
        from dualloop.engine import Engine, Order
        from dualloop.prbf import PolicyRuntime
        from unittest.mock import Mock
        policy=PolicyRuntime.build(PRBFFlags(forecast=2,shadow=False))
        policy.forecaster.predict=Mock(side_effect=RuntimeError("predictor offline"))
        def execute(c):
            c.phase("approach")
            c.phase("descend")
            return {"ok": True,"stage":"done"}
        e=Engine(lambda req:"观",execute,policy=policy)
        try:
            self.assertEqual(e.submit(Order(1,"x",10,"观")).result(5)["status"],"done")
            policy.forecaster.predict.assert_called_once()
            self.assertEqual(policy.reservations.snapshot()["active"],0)
        finally:
            e.close()

    def test_forecast_preview_creates_and_releases_soft_reservation(self) -> None:
        _install_motion_stub()
        from dualloop.contracts import PRBFFlags
        from dualloop.engine import Engine, Order
        from dualloop.forecast import ForecastConfig
        from dualloop.prbf import PolicyRuntime

        policy = PolicyRuntime.build(
            PRBFFlags(forecast=1),
            forecast_config=ForecastConfig(
                fixed_offsets_ns={"descend": 0},
                next_stage={"approach": "descend"},
            ),
        )

        def execute(c):
            c.phase("approach")
            time.sleep(0.001)
            c.phase("descend")
            return {"ok": True, "stage": "done"}

        engine = Engine(lambda req: "观", execute, policy=policy)
        self.assertEqual(engine.submit(Order(1, "x", 10, "观")).result(5)["status"], "done")
        engine.close()
        self.assertEqual(policy.reservations.snapshot()["released"], 1)
        self.assertEqual(policy.reservations.snapshot()["active"], 0)


if __name__ == "__main__":
    unittest.main()
