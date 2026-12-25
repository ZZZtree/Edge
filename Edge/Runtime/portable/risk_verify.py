from risk_search import *
from risk_rank import cases

if __name__ == "__main__":
    sizes.update(objects)
    rows = {r["seed"]: r for r in cases()}
    with (out / "recheck.jsonl").open("w") as f:
        for file in sorted(out.glob("extra*.jsonl")):
            for x in map(json.loads, file.open()):
                z = x["trace"][-1]
                if not z["accept"]:
                    continue
                r = rows[x["seed"]]
                b = OneShot(int(file.stem[-2:]))
                try:
                    o = reset(b, r["pos"], x["seed"], r["arm"])
                    actual = execute(b, o, z["v"], True)
                    print(
                        json.dumps(dict(seed=x["seed"], mode=x["mode"], actual=actual)),
                        file=f,
                    )
                    print(
                        x["seed"],
                        x["mode"],
                        actual["accept"],
                        actual["audit_ok"],
                        actual["delta"],
                    )
                finally:
                    b.close()
