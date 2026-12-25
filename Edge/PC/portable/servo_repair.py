from repair import *
from gen_policy import rank


class Servo(Trial):
    def plan(self, r, start):
        if r.skill == "carry" and self.vis and self.vis[0]:
            delta = np.array([0, 0, 0.1]) - np.subtract(
                self.vis[0]["xyz"], self.obs["xyz"]
            )
            adjust = np.clip(0.85 * delta, -0.012, 0.012)
            a = self.a
            q = self.path[21].copy()
            prop = []
            for j, target in enumerate(self.path[22:], 1):
                a.fk(target)
                xyz, rot = a.pose("r")
                nextq = a.solve("r", (xyz + adjust * (j / 10), rot), q)
                if nextq is None or a.check(a.path(q, nextq)):
                    break
                prop.append(nextq)
                q = nextq
            if len(prop) == 10:
                self.path[22:] = prop
                self.adjust = adjust.tolist()
        return super().plan(r, start)

    def test(self, commit=False):
        r = super().test(commit)
        r["adjust"] = getattr(self, "adjust", None)
        return r


def repairs(phase):
    return {
        r["seed"]: r
        for f in root.glob(phase + "_*.jsonl")
        for r in map(json.loads, f.open())
    }


def adapt(arg):
    phase, i = arg
    sizes.update(novel)
    b = RepairArm(i)
    extra = repairs(phase)
    try:
        with (root / f"correct_{phase}_{i}.jsonl").open("w") as f:
            for r in load(phase):
                if r["i"] != i:
                    continue
                old = play(r, prior, "rsi")
                k = old["order"][-1]
                targets = {}
                b.shift = 0
                b.axis = 0
                if r["options"][k]["accept"]:
                    targets[k] = run_case(b, r["pose"], r["seed"], int(k), Servo)
                if r["seed"] in extra:
                    for tag, v in extra[r["seed"]]["candidates"].items():
                        if v["accept"]:
                            targets[tag] = test(b, r, tag, Servo)
                print(
                    json.dumps(dict(seed=r["seed"], data=targets)), file=f, flush=True
                )
    finally:
        b.close()
    print(phase, i, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(
            pool.map(
                adapt,
                [
                    (phase, i)
                    for phase in ("known", "novel")
                    for i in (novel if phase == "novel" else [1, 21, 3, 20, 16])
                ],
            )
        )
