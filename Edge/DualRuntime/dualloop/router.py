"""R: a small, explainable, cost-aware routing table.

The router does not know model filenames or robot geometry.  Backends are
descriptor rows supplied by config/runtime statistics.  Tier order is
``cache -> geometry -> light -> large``; a caller can explicitly request the
large tier for a new/complex semantic task without trying every tier.
"""

from __future__ import annotations

from dataclasses import dataclass
from time import monotonic_ns
from typing import Callable, Mapping

from .contracts import RequestSpec, RouteDecision, StateSnapshot


TIER_ORDER = ("cache", "geometry", "light", "large")


@dataclass(frozen=True)
class BackendProfile:
    name: str
    tier: str
    kinds: tuple[str, ...]
    quality: float = 1.0
    latency_p50_ms: float = 0.0
    latency_p95_ms: float = 0.0
    queue_p95_ms: float = 0.0
    cold_start_ms: float = 0.0
    transfer_cost_ms: float = 0.0
    retry_cost_ms: float = 0.0
    resident: bool = True
    available: bool = True
    coverage: tuple[str, ...] = ()

    def expected_cost_ms(self) -> float:
        cold = 0.0 if self.resident else self.cold_start_ms
        # Expected retry penalty: a low-quality answer is not free even when
        # its first-call latency is short.
        retry = max(0.0, 1.0 - self.quality) * self.retry_cost_ms
        return self.latency_p95_ms + self.queue_p95_ms + cold + self.transfer_cost_ms + retry


class Router:
    def __init__(self, profiles: Mapping[str, BackendProfile] | None = None):
        self.profiles = dict(profiles or {})

    def choose(
        self,
        request: RequestSpec,
        state: StateSnapshot | None = None,
        *,
        now_ns: int | None = None,
    ) -> RouteDecision:
        """Choose a backend or return an explicit no-backend reason."""

        rejected: list[tuple[str, str]] = []
        eligible: list[BackendProfile] = []
        for profile in self.profiles.values():
            if not profile.available:
                rejected.append((profile.name, "unavailable"))
                continue
            if request.kind not in profile.kinds:
                rejected.append((profile.name, "kind_not_covered"))
                continue
            if profile.quality < request.min_quality:
                rejected.append((profile.name, "quality_below_requirement"))
                continue
            if request.deadline_ns is not None and now_ns is not None:
                remaining_ms = (request.deadline_ns - now_ns) / 1e6
                if profile.expected_cost_ms() > remaining_ms:
                    rejected.append((profile.name, "deadline"))
                    continue
            eligible.append(profile)

        if request.direct_large:
            eligible = [p for p in eligible if p.tier == "large"]
        if not eligible:
            return RouteDecision(
                backend=None,
                tier=None,
                rejected=tuple(rejected),
                reason="no_eligible_backend",
            )

        rank = {name: i for i, name in enumerate(TIER_ORDER)}
        eligible.sort(
            key=lambda p: (
                rank.get(p.tier, len(TIER_ORDER)),
                p.expected_cost_ms(),
                p.name,
            )
        )
        chosen = eligible[0]
        alternatives = tuple(p.name for p in eligible[1:])
        return RouteDecision(
            backend=chosen.name,
            tier=chosen.tier,
            alternatives=alternatives,
            rejected=tuple(rejected),
            reason="direct_large" if request.direct_large else "lowest_tier_then_cost",
            expected_cost_ms=round(chosen.expected_cost_ms(), 3),
        )


class RoutingError(RuntimeError):
    pass


class RoutedPlanner:
    """Callable adapter that routes one logical planning request.

    It can be passed directly as ``Engine(brain=...)`` or as a replacement
    for ``Brain.__call__``.  ``kind_fn`` and ``direct_large_fn`` let the
    caller describe the task without teaching the router model names.
    """

    def __init__(
        self,
        router: Router,
        backends: Mapping[str, Callable],
        *,
        kind: str | Callable[[Mapping], str] = "plan",
        direct_large: bool | Callable[[Mapping], bool] = False,
        min_quality: float = 0.0,
        telemetry=None,
    ):
        missing = set(backends) - set(router.profiles)
        if missing:
            raise ValueError("backends have no profiles: " + ",".join(sorted(missing)))
        self.router = router
        self.backends = dict(backends)
        self.kind = kind
        self.direct_large = direct_large
        self.min_quality = min_quality
        self.telemetry = telemetry
        self._seq = 0

    def __call__(self, request):
        self._seq += 1
        kind = self.kind(request) if callable(self.kind) else self.kind
        large = (
            self.direct_large(request)
            if callable(self.direct_large)
            else self.direct_large
        )
        spec = RequestSpec(
            request_id="route-" + str(self._seq),
            kind=kind,
            direct_large=bool(large),
            min_quality=self.min_quality,
        )
        decision = self.router.choose(spec, now_ns=monotonic_ns())
        if self.telemetry is not None:
            self.telemetry.emit(
                "route",
                request_id=spec.request_id,
                kind=kind,
                backend=decision.backend,
                tier=decision.tier,
                reason=decision.reason,
                alternatives=decision.alternatives,
                rejected=decision.rejected,
                expected_cost_ms=decision.expected_cost_ms,
            )
        if decision.backend is None or decision.backend not in self.backends:
            raise RoutingError("no eligible backend for " + kind)
        return self.backends[decision.backend](request)
