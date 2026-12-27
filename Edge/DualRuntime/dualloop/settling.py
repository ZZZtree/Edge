"""Post-release state scoped to one object and one simulated transfer."""
import math
from dataclasses import dataclass


@dataclass
class Settlement:
    dwell: float = 0.080
    limit: float = 2.0
    since: float = None
    state: str = "released"

    def update(self, elapsed, verdict):
        if self.state in ("stable", "invalid", "timeout"):
            raise RuntimeError("terminal settlement")
        if verdict not in ("ok", "moving"):
            self.state = "invalid"
            return verdict
        if verdict == "moving":
            self.since = None
            self.state = "settling"
        else:
            if self.since is None:
                self.since = elapsed
            self.state = "confirming"
            if elapsed - self.since >= self.dwell - 1e-9:
                self.state = "stable"
                return "ok"
        if elapsed >= self.limit - 1e-9:
            self.state = "timeout"
            return "settle_timeout"
        return None


def confirm(b, d, goal, initial, control, monitor, report, verify, score):
    if initial not in ("moving", "ok"):
        return initial
    import mujoco as mj
    machine = Settlement()
    start = float(d.time)
    addr = int(b.m.jnt_dofadr[b.m.body(b.scene_names[b.i] if hasattr(b, "scene_names")
                                        else "object").jntadr[0]])
    report.update(target=b.i, goal=goal, initial=initial, events=[])
    verdict = initial
    step = 0
    while True:
        control.check()
        elapsed = float(d.time) - start
        v = d.qvel[addr:addr+6]
        linear, angular = math.hypot(*v[:3]), math.hypot(*v[3:])
        if d.warning.number.any() or not math.isfinite(linear + angular + elapsed):
            verdict = "unstable"
        elif score(b, d, b.origin)[1]:
            verdict = "settle_contact"
        prior = machine.state
        result = machine.update(elapsed, verdict)
        if prior != machine.state or step % 50 == 0:
            report["events"].append(dict(ms=round(elapsed*1000, 3), state=machine.state,
                verdict=verdict, mm_s=round(linear*1000, 4), rad_s=round(angular, 5)))
        if result is not None:
            report.update(result=result, elapsed_ms=round(elapsed*1000, 3))
            monitor("verify", d)
            return result
        mj.mj_step(b.m, d)
        step += 1
        if step % 10 == 0:
            monitor("settle", d)
        verdict = verify(b, d, b.i, goal)
