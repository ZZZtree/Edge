"""Simulation-only repair proposals. Audit flags never enter the decision."""

from gen_collect import *
from adaptive_hand import Trial, configure, detect, tips, pitch, grasp
from gen_policy import load, play

root = OUT / "repair"
root.mkdir(exist_ok=True)
prior = json.loads((dest / "policy.json").read_text())


def diagnose(reason):
    if reason.startswith("IK"):
        return "reach"
    if reason in ("pad_clearance", "collision", "tracking error"):
        return "clearance"
    if reason in ("target_lost", "lost_visual", "target_changed", "no_vision"):
        return "observe"
    if reason in ("dropped", "visual_drift"):
        return "slip"
    return "miss"


def failure(trace):
    # Keep the failure which progressed furthest, not the last reversed IK rejection.
    return diagnose(max(trace, key=lambda t: t.get("sim", 0))["reason"])


def propose(b, o, name):
    k = configure(b, o, 0)
    if not b.flat:
        return k, o
    y, angle, cx, z = b.config
    shift = 0
    if name == "reach":
        y = float(np.clip(y, -5, 12))
        z += 0.001
    elif name == "clearance":
        y = float(np.clip(y, 0, 16))
        z += 0.0035
    elif name == "miss":
        y = float(np.clip(y, -4, 9))
        shift = 0.008
        cx += 0.003
        z -= 0.001
    elif name == "slip":
        y = float(np.clip(y, -3, 14))
        shift = -0.005
        angle -= 5
        z = (
            -min((p @ pitch(angle).T)[:, 2].min() for p in tips(b, b.pre))
            + 5
            + 0.15 * max(o["width"] - 22, 0)
        ) / 1000
        cx += 0.011
    else:
        raise ValueError(name)
    b.config = (y, angle, cx, z)
    b.shift = shift
    return k, o


class RepairArm(Arm):
    def plan(self, k, o, offset=0):
        if self.flat and self.shift:
            rad = np.deg2rad(self.axis)
            o = dict(
                o,
                xyz=(
                    np.array(o["xyz"])
                    + self.shift * np.array([-np.sin(rad), np.cos(rad), 0])
                ).tolist(),
            )
        return super().plan(k, o, offset)


def test(b, row, name, cls=Trial, commit=False):
    start = time.perf_counter()
    b.seed = row["seed"]
    b.reset(dict(pose=row["pose"]))
    o = detect(b.capture(b.d), b.seed, 0.255, True)
    if not o or not o["flat"]:
        return dict(reason="no_vision", accept=False, audit_ok=False, sim=0, cost=0)
    b.axis = o["yaw"]
    k, o = propose(b, o, name)
    p = cls(b, o, "PD" + k + "LXH")
    r = p.test(commit=commit)
    r.update(
        config=b.config,
        shift=b.shift,
        clearance=getattr(p, "clearance", None),
        forbidden=sum(x[1] for x in p.audit),
        cost=(time.perf_counter() - start) * 1000,
    )
    return r


names = ["reach", "clearance", "miss", "slip"]


def collect(arg):
    phase, i = arg
    sizes.update(novel)
    b = RepairArm(i)
    try:
        with (root / f"{phase}_{i}.jsonl").open("w") as f:
            for r in load(phase):
                if r["i"] != i:
                    continue
                old = play(r, prior, "rsi")
                t = [r["options"][k] for k in old["order"]]
                o = r["options"]["0"].get("sensor")
                if t[-1]["accept"] or not o or not o["flat"]:
                    continue
                reason = failure(t)
                if reason == "observe":
                    continue
                cand = {k: test(b, r, k) for k in names}
                print(
                    json.dumps(dict(seed=r["seed"], why=reason, candidates=cand)),
                    file=f,
                    flush=True,
                )
    finally:
        b.close()
    print(phase, i, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(
            pool.map(
                collect,
                [
                    (phase, i)
                    for phase in ("learn", "gate", "known", "novel")
                    for i in (novel if phase == "novel" else [1, 21, 3, 20, 16])
                ],
            )
        )
