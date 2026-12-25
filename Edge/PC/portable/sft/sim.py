from angle_rsi import *
import sys

p = Path("sft")


def worker(i):
    sizes.update(objects)
    b = AngleArm(i)
    rows = read("pool")
    hist = [r for r in rows if r["i"] != i]
    try:
        with (p / f"sim{i}.jsonl").open("w") as f:
            for r in rows:
                if r["i"] != i:
                    continue
                seed = r["seed"]
                o = reset(b, r["pos"], seed, r["arm"])
                assert o == r["o"]
                tr = []
                ok = False
                for v in [[0] * 6] + [x[3] for x in suggest(o, hist)]:
                    z = attempt(b, o, v)
                    tr.append(z["reason"])
                    if z["accept"]:
                        act = attempt(b, o, v, True)
                        ok = act["accept"] and act["audit_ok"]
                        break
                    if z["reason"] == "target_changed":
                        break
                print(json.dumps(dict(seed=seed, ok=ok, trace=tr)), file=f, flush=True)
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(worker, objects))
