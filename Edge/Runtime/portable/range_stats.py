import json, csv, statistics as st, collections
from pathlib import Path

folder = Path("results/brain3/range")


def read():
    return [
        json.loads(l)
        for f in sorted(folder.glob("run*.jsonl"))
        for l in f.read_text().splitlines()
    ]


def valid(z):
    return int(z["accept"] and z["audit_ok"])


def metrics(r, m):
    if not r["o"]:
        return [0] * 6
    tr = r["range" if m == "fallback" else m]["trace"][: 8 if m == "fallback" else 5]
    z = tr[-1]
    return [
        valid(tr[0]),
        valid(z),
        len(tr),
        int(z["accept"] and not z["audit_ok"]),
        sum(t["sim"] > 0 for t in tr),
        sum(t["reason"].startswith("IK") for t in tr),
    ]


def summarize(a):
    return [
        list(map(sum, zip(*(metrics(r, m) for r in a))))
        for m in ("base", "clip", "range", "fallback")
    ]


def main():
    rows = read()
    mem = json.loads((folder / "memory.json").read_text())
    assert len(rows) == len({r["seed"] for r in rows}) == 60 and not set(
        r["seed"] for r in rows
    ) & set(x["seed"] for x in mem)
    print(
        "distinct",
        sum(r.get("distinct", 0) for r in rows),
        "memory",
        len(mem),
        "hits",
        sum(bool(r["o"] and r["range"]["prior"]) for r in rows),
    )
    print(
        "commits",
        sum("commit" in r for r in rows),
        sum(valid(r["commit"]) for r in rows if "commit" in r),
    )
    for r in rows:
        if "commit" in r:
            assert metrics(r, "range")[1] == valid(r["commit"])
    for g in ["all", "flat", "upright", "steep"] + sorted(
        set(r["dim"][0] for r in rows)
    ):
        a = [
            r
            for r in rows
            if g == "all"
            or g == "flat"
            and not r["pos"][1]
            or g == "upright"
            and r["pos"][1]
            or g == "steep"
            and not r["pos"][1]
            and abs(r["pos"][2]) > 60
            or g == r["dim"][0]
        ]
        print(g, len(a), summarize(a))
    for m in ["base", "clip"]:
        print(
            m,
            "changes",
            collections.Counter(
                metrics(r, "range")[1] - metrics(r, m)[1] for r in rows
            ),
        )
    print(
        "local results",
        collections.Counter(
            len(r["range"]["trace"]) if r["range"]["trace"][-1]["accept"] else "fail"
            for r in rows
            if r["o"] and r["range"]["prior"]
        ),
    )
    with (folder / "bench.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "种子",
                "直径mm",
                "长度mm",
                "直立",
                "角度",
                "X偏移",
                "Y偏移",
                "经验支持数",
                "置信权重",
            ]
            + [
                m + "_" + k
                for m in ("原版", "固定规则", "范围搜索", "完整回退")
                for k in (
                    "首选通过",
                    "最终通过",
                    "候选数",
                    "误放",
                    "进入运动仿真",
                    "IK拒绝",
                )
            ]
        )
        for r in rows:
            p = r["range"]["prior"] or {} if r["o"] else {}
            w.writerow(
                [
                    r["seed"],
                    *r["dim"],
                    *r["pos"][1:],
                    p.get("support", 0),
                    round(p.get("confidence", 0), 3),
                    *sum(summarize([r]), []),
                ]
            )


if __name__ == "__main__":
    main()
