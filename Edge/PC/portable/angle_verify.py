from angle_stats import *
import range_run


class Audit(range_run.Servo):
    def test(self, commit=False):
        z = super().test(commit)
        z["stable"] = sum(g and 90 <= p[2] <= 110 for g, _, p in self.audit[-42:])
        z["forbidden"] = sum(x[1] for x in self.audit)
        return z


def verify(i):
    range_run.Servo = Audit
    sizes.update(objects)
    b = AngleArm(i)
    rows = {r["seed"]: r for r in read("pool")}
    seen = set()
    try:
        with (dest2 / f"commit{i}.jsonl").open("w") as f:
            for x in data():
                key = x["seed"], x["selected"]
                if x["i"] != i or key in seen or not (x["win"] or x["false"]):
                    continue
                seen.add(key)
                r = rows[x["seed"]]
                o = reset(b, r["pos"], r["seed"], r["arm"])
                z = attempt(b, o, json.loads(x["selected"]), True)
                assert z["accept"] and z["audit_ok"] == bool(x["win"])
                print(
                    json.dumps(
                        dict(seed=r["seed"], param=x["selected"], actual=z), default=int
                    ),
                    file=f,
                    flush=True,
                )
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(verify, objects))
