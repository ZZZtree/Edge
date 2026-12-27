"""Conservative dispatch. No benchmark goal, seed, or simulation labels."""

from collections import deque
from dataclasses import replace
from time import monotonic_ns
import re
from .contracts import RequestSpec
from .router import BackendProfile

# Only literal, supported single actions. Negation, ambiguity, compound goals
# and recovery always go to the configured semantic backend.
NOUN = r"(?:黄色细柱|蓝色方盒|红色圆柱|青色短罐|绿色饮料罐|带把手的杯子)"
SIMPLE = re.compile(r"(?:请)?把" + NOUN + r"(抬升10厘米并保持|提起并右移10厘米)[。！]?")


def literal(text, width):
    m = SIMPLE.fullmatch(text.strip())
    if not m or not 0 < width <= 100:
        return None
    return (
        "近降"
        + ("捏" if width <= 25 else "握")
        + "升"
        + ("持" if m[1].startswith("抬") else "右")
    )


class Dispatch:
    def __init__(self, engine):
        self.e = engine
        self.router = engine.policy.router
        self.costs = {}
        self.profiles = {
            "literal": BackendProfile("literal", "geometry", ("plan",)),
            "semantic": BackendProfile("semantic", "large", ("plan", "repair")),
        }

    def call(self, c, req, repair=False):
        start = monotonic_ns()
        c.check()
        code = None if repair else literal(c.order.text, c.order.width)
        spec = RequestSpec(
            f"{c.rev}/{c.id}/{start}",
            "repair" if repair else "plan",
            deadline_ns=int(c.until * 1e9),
            cancel_token=str(c.rev),
        )
        with self.e.cv:
            self.router.profiles = dict(self.profiles)
            self.router.profiles["literal"] = replace(
                self.profiles["literal"], available=code is not None
            )
            d = self.router.choose(spec, now_ns=start)
        name = d.backend
        if name is None:
            c.emit("route", backend=None, rejected=d.rejected)
            raise TimeoutError("deadline")
        try:
            if name == "literal":
                result = code
            else:
                with self.e.model_lock:
                    c.check()
                    result = self.e.brain(req)
            c.check()
            return result
        finally:
            ms = (monotonic_ns() - start) / 1e6
            with self.e.cv:
                bucket = self.costs.setdefault(name, deque(maxlen=128))
                bucket.append(ms)
                self.profiles[name] = replace(
                    self.profiles[name],
                    latency_p95_ms=sorted(bucket)[int(0.95 * (len(bucket) - 1))],
                )
            c.emit(
                "route",
                backend=name,
                kind=spec.kind,
                elapsed_ms=ms,
                alternatives=d.alternatives,
                rejected=d.rejected,
                reason=d.reason,
            )
