from range_stats import *


def confirm():
    a = [
        json.loads(l)
        for f in sorted(folder.glob("confirm*.jsonl"))
        for l in f.read_text().splitlines()
    ]
    assert len(a) == 48 and len({r["seed"] for r in read() + a}) == 108
    modes = ["clip", "geo", "safe"]
    for m in modes:
        print(
            m,
            list(map(sum, zip(*(metrics(r, m) for r in a)))),
            sum(bool(r[m]["reverse_check"]) for r in a),
        )
    print("hits", sum(r["safe"]["prior"] != None for r in a))
    print(
        "commits",
        sum("commit" in r for r in a),
        sum(valid(r["commit"]) for r in a if "commit" in r),
    )
    for r in a:
        assert len(r["safe"]["trace"]) <= 5
        assert metrics(r, "safe")[1] == (valid(r["commit"]) if "commit" in r else 0)
        if metrics(r, "safe")[:2] != metrics(r, "geo")[:2]:
            print(r["seed"], r["dim"], r["pos"][2], [metrics(r, k)[:3] for k in modes])
    with (folder / "confirm.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "种子",
                "直径",
                "长度",
                "摆角",
                "偏移X",
                "偏移Y",
                "支持数",
                "置信权重",
                "推荐下界",
                "推荐上界",
            ]
            + [
                m + k
                for m in ("固定规则", "几何", "经验")
                for k in ("首选", "通过", "预演数", "误放", "进入运动仿真", "IK拒绝")
            ]
        )
        for r in a:
            p = r["safe"]["prior"] or {}
            w.writerow(
                [
                    r["seed"],
                    *r["dim"],
                    *r["pos"][2:],
                    p.get("support", 0),
                    round(p.get("confidence", 0), 3),
                    *[str([round(z, 2) for z in p.get(k, [])]) for k in ("lo", "hi")],
                    *[n for m in modes for n in metrics(r, m)],
                ]
            )
    if (folder / "timed.jsonl").exists():
        timing = list(map(json.loads, (folder / "timed.jsonl").open()))
        for m in modes:
            v = [r for r in timing if r["mode"] == m]
            print(
                m,
                len(v),
                *[
                    round(fun([x["elapsed"] for x in v]), 1)
                    for fun in [st.mean, st.median]
                ],
                round(st.mean(x["prep"] for x in v), 2)
            )


if __name__ == "__main__":
    confirm()
