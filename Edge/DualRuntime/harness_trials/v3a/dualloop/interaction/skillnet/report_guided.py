"""Audit frozen artifacts, paired exact McNemar tests, release gates. No GPU needed."""

from pathlib import Path
import csv, hashlib, statistics, math, json, sys


def analyze(out):
    def read(f):
        return json.loads((out / f).read_text(encoding="utf8"))

    for k, d in read("frozen.json").items():
        assert hashlib.sha256((out / (k + "-3.pt")).read_bytes()).hexdigest() == d
    lock = read("lock.json")
    cases = lock["cases"]
    for i in range(4):
        print(
            "dev",
            i,
            {
                m: sum(v.get("ok", 0) for v in x.values())
                for m, x in read(f"dev{i}.json").items()
            },
        )
        if i:
            print("advice", {m: z["raw"] for m, z in read(f"advice{i}.json").items()})
    seen = set()
    for tag, (start, n) in [
        ("dev0", lock["splits"]["dev"]),
        ("held", lock["splits"]["sealed"]),
        ("edge", (648000, 90)),
    ]:
        if tag == "edge" and not (out / "edge.csv").exists():
            continue
        with (out / (tag + ".csv")).open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == n * (1 if tag == "dev0" else 8)
        seeds = set(range(start, start + n))
        assert not seen & seeds
        seen.update(seeds)
        if tag == "dev0":
            continue
        print(tag, "success / N", n, cases, "mean / P95 ms")
        stats = {}
        passed = {}
        for name in ["A0", "A1", "A2", "A3", "A4", "A5", "historical", "geo"]:
            d = [x for x in rows if x["mode"] == name]
            assert len(d) == n and {int(x["seed"]) for x in d} == seeds
            assert all(
                x["case"] == cases[((int(x["seed"]) - start) // 3) % 5] for x in d
            )
            passed[name] = {x["seed"] for x in d if x["status"] == "ok"}
            stats[name] = [
                sum(x["status"] == "ok" and x["case"] == c for x in d) for c in cases
            ]
            t = sorted(float(x["ms"]) for x in d)
            print(
                name,
                len(passed[name]),
                stats[name],
                round(statistics.mean(t), 2),
                round(t[math.ceil(0.95 * n) - 1], 2),
            )
        for cand in ["A3", "A4"]:
            eligible = all(x >= y for x, y in zip(stats[cand], stats["A0"]))
            for rival in ["A0", "A1", "A2", "A5", "geo"]:
                w = len(passed[cand] - passed[rival])
                l = len(passed[rival] - passed[cand])
                p = min(
                    1.0,
                    2
                    * sum(math.comb(w + l, j) for j in range(min(w, l) + 1))
                    / 2 ** (w + l),
                )
                print(cand, rival, "win/loss", w, l, "p", round(p, 7))
                if rival in ["A1", "A2"]:
                    eligible &= w > l and p < 0.05
            print(cand, "eligible for review", eligible)


if __name__ == "__main__":
    analyze(Path(sys.argv[1]))
