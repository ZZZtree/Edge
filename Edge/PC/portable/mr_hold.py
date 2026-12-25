from motion.carry import Integrated, Carry
from whole_v2 import root, json, np
from time import perf_counter


def read(name):
    return [
        json.loads(x)
        for x in (root / "results" / name).read_text(encoding="utf8").splitlines()
    ]


if __name__ == "__main__":
    with (root / "results/mr_hold.jsonl").open("w") as f:
        for r in read("whole2.jsonl"):
            if not r["result"]:
                continue
            b = Integrated(r["idx"] // 6)
            try:
                b.reset(r)
                if len(r["trace"]) == 2:
                    for _ in range(20):
                        b.step(b.d, b.start, np.zeros(20))
                obs = b.observe(b.d)
                k = r["trace"][-1]["k"]
                d = dict(idx=r["idx"], name=r["name"], skill=k, prior=r["ok"])
                for key in ["base", "pause"]:
                    t = perf_counter()
                    d[key] = Carry(b, k, obs, key == "pause").execute()
                    d[key]["ms"] = (perf_counter() - t) * 1000
                print(json.dumps(d, ensure_ascii=False), file=f, flush=True)
                print(
                    d["idx"],
                    d["base"]["why"],
                    d["pause"]["why"],
                    d["pause"]["held"],
                    flush=True,
                )
            finally:
                b.close()
