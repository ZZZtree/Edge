"""A9 direct-call baseline: no Engine queues/workers, same physical execute.

The planner and physical execution are the same callables used by the
Engine-backed runner.  This is intentionally a baseline for comparison, not
a PRBF policy; it is opt-in via ``bench_policy --direct``.
"""

from __future__ import annotations

from time import monotonic
from types import SimpleNamespace

from .skills import registry


class DirectControl:
    """Minimal Control-compatible context for table.run_one."""

    def __init__(self, order, reg):
        self.reg = reg
        self.order = order
        self.goal = order.goal
        self.id = 0
        self.rev = 0
        self.until = monotonic() + float(getattr(order, "timeout", 120))
        self.state = SimpleNamespace(
            revision=0, active=0, phase="idle", observed=(), stamp=0.0
        )
        # table.run_one and the shadow adapters only read this shape.
        self.e = SimpleNamespace(state=self.state, policy=None, telemetry=None)
        self.hand = "A"
        self.nodes = ()
        self.code = ""

    def check(self):
        # Direct baseline has no cancellation/version protocol.
        return None

    def emit(self, *args, **kwargs):
        return None

    def phase(self, name):
        self.state.phase = name
        self.state.stamp = monotonic()

    def observe(self, o):
        self.state.observed = tuple(o["xyz"]) + (o["width"], o["yaw"])
        self.state.stamp = monotonic()

    def bind(self, code):
        raw = code
        if code.endswith("升") and self.goal == "持":
            code += "持"
        if code.endswith("右持") and self.goal == "右":
            code = code[:-1]
        self.emit("plan", raw=raw, code=code)
        self.nodes = self.reg.compile(code, self.goal)
        self.code = code
        self.hand = "B" if "捏" in code else "A"

    def requests(self):
        from motion.runtime import Request

        names = []
        for n in self.nodes:
            if n.token in "盒盘立":
                break
            names.append("close" if n.token in "握捏" else n.id)
        if names[-1] != "hold":
            names.append("hold")
        return [
            Request(
                s,
                s,
                "r",
                (),
                deps=(names[i - 1],) if i else (),
                resources=("table", "r:arm", "r:hand"),
            )
            for i, s in enumerate(names)
        ]


def _plan(control, request, planner):
    for attempt in range(2):
        control.check()
        raw = planner(request)
        control.check()
        try:
            control.bind(raw)
            return raw
        except ValueError:
            if attempt or raw in ("停", "缺"):
                raise
            request["text"] += (
                "。上次计划未通过检查，请重新规划，末步必须是" + control.order.goal
            )
    raise RuntimeError("planning retry exhausted")


def run_direct(orders, planner, execute):
    """Execute orders one by one without Engine queues or workers."""

    reg = registry()
    rows = []
    for order in orders:
        c = DirectControl(order, reg)
        request = reg.prompt(order.text, order.width)
        _plan(c, request, planner)
        result = execute(c)
        if not result["ok"]:
            trace = result.get("trace", [])
            reason = trace[-1]["reason"] if trace else result["stage"]
            if trace and trace[-1].get("post"):
                reason = trace[-1]["post"][-1]
            if result["stage"] == "grasp" and reason not in (
                "target_lost",
                "lost_visual",
                "target_changed",
            ):
                before = c.code
                retry = reg.prompt(order.text, order.width)
                retry["text"] += (
                    f"。预演{before}失败，原因{reason}。"
                    "只允许改变手势，无法修正回复缺。"
                )
                raw = planner(retry)
                if raw == before.translate(str.maketrans("握捏", "捏握")):
                    c.bind(raw)
                    old = result
                    result = execute(c)
                    result["previous"] = old
        rows.append(
            {
                "id": c.id,
                "status": "done" if result["ok"] else "failed",
                "result": result,
            }
        )
    return rows
