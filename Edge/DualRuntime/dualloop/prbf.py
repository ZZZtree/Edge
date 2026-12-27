"""Explicit construction of the optional PRBF policy set.

Callers pass this object to the future dualloop adapters; no default path
constructs it and no policy is active unless a flag is enabled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .body_gate import BodyGate, LeaseManager, SkillRequirement
from .contracts import PRBFFlags
from .forecast import ForecastConfig, ReservationManager, StageForecaster
from .perception_gate import PerceptionGate, PerceptionGateConfig
from .router import BackendProfile, Router
from .telemetry import Telemetry


@dataclass
class PolicyRuntime:
    flags: PRBFFlags = field(default_factory=PRBFFlags)
    telemetry: Telemetry | None = None
    leases: LeaseManager = field(default_factory=LeaseManager)
    perception: PerceptionGate | None = None
    body: BodyGate | None = None
    router: Router | None = None
    forecaster: StageForecaster | None = None
    reservations: ReservationManager | None = None

    @classmethod
    def build(
        cls,
        flags: PRBFFlags | None = None,
        *,
        telemetry: Telemetry | None = None,
        perception_config: PerceptionGateConfig | None = None,
        forecast_config: ForecastConfig | None = None,
        router_profiles: Mapping[str, BackendProfile] | None = None,
        requirements: Mapping[str, SkillRequirement] | None = None,
        leases: LeaseManager | None = None,
    ) -> "PolicyRuntime":
        flags = flags or PRBFFlags()
        leases = leases or LeaseManager()
        if flags.forecast and forecast_config is None:
            from .workspace import defaults
            forecast_config=defaults()
        return cls(
            flags=flags,
            telemetry=telemetry,
            leases=leases,
            perception=(
                PerceptionGate(perception_config, shadow=flags.shadow)
                if flags.perception
                else None
            ),
            body=(
                BodyGate(requirements or {}, leases=leases)
                if flags.body
                else None
            ),
            router=(
                Router(router_profiles or {})
                if flags.router
                else None
            ),
            forecaster=(
                StageForecaster(forecast_config or ForecastConfig())
                if flags.forecast
                else None
            ),
            reservations=(
                ReservationManager() if flags.forecast else None
            ),
        )

    def reset_world(self) -> None:
        """Clear cross-world perception state; leases are released by owners."""

        if self.perception is not None:
            self.perception.reset()
