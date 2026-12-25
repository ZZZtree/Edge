"""Reproduce all comparisons using saved traces, without a model or robot."""

from brain_stack import read, decode, match, out, collections, json
import statistics as st, math, csv


def data(a):
    a = sorted(a)
    return [
        round(v, 2) for v in (st.mean(a), st.median(a), a[math.ceil(len(a) * 0.95) - 1])
    ]


def ok(x):
    return int(x["audit_ok"] and x["accept"])


def metrics():
    s = {}
    for name in ("trials", "filtered"):
        cases = read(name)
        assert len(cases) == 100
        vec = [v for r in cases for v in r["options"].values()]
        s[name] = dict(
            position_mm=data([r["err"] for r in cases]),
            detect=data([r["detect"] for r in cases]),
            tp=sum(map(ok, vec)),
            fp=sum(x["accept"] and not x["audit_ok"] for x in vec),
            fn=sum(not x["accept"] and x["audit_ok"] for x in vec),
        )
    req = read("plans")
    ans = read("plans_native")
    assert len(req) == len(ans) and all(
        x["raw"] == y["raw"] and x["text"] == y["user"] for x, y in zip(req, ans)
    )
    for m in ["full", "short", "rsi", "letters", "other"]:
        v = [(x, y) for x, y in zip(req, ans) if x["mode"] == m]
        s[m] = dict(
            n=len(v),
            valid=sum(match(decode(x["raw"]), x["goal"]) for x, y in v),
            ms=data([y["ms"] for x, y in v]),
            ttft=data([y["ttft"] for x, y in v]),
        )
    for group in ["execution", "unseen"]:
        rr = read(group)
        assert len(rr) == (40 if group == "execution" else 24)
        vals = collections.Counter()
        for r in rr:
            options = r.get("options") or next(
                row["options"] for row in cases if [row["i"], row["n"]] == r["key"]
            )
            code = decode(r["raw"]).removeprefix("I")
            assert match(code, "X")
            base = options[code[2]]
            vals["no_memory"] += ok(base)
            vals["physical_only"] += base["audit_ok"]
            vals["routed"] += ok(r["attempts"][0])
            vals["hits"] += bool(r["hint"])
            vals["final"] += int(r["committed"] and ok(r["result"]))
            vals["commit"] += r["committed"]
            vals["retries"] += int(len(r["attempts"]) > 1)
            vals["no_memory_with_retry"] += ok(
                base if base["accept"] else options["A" if code[2] == "B" else "B"]
            )
            vals["base_retries"] += int(not base["accept"])
            vals["base_preview_ms"] += base["ms"] + (
                0 if base["accept"] else options["A" if code[2] == "B" else "B"]["ms"]
            )
            a = options[r["plan"][2]]
            vals["routed_preview_ms"] += a["ms"] + (
                0 if a["accept"] else options["A" if r["plan"][2] == "B" else "B"]["ms"]
            )
        s[group] = dict(vals)
    online = read("online")
    assert len(online) == 9
    s["online"] = dict(
        accepted=sum(x["committed"] for x in online),
        passed=sum(ok(x["result"]) for x in online if x["committed"]),
        wall_ms=data([x["elapsed"] for x in online]),
        pre_ms=data(
            [
                x["before_commit_ms"] + x["sensor_and_request"]
                for x in online
                if x["committed"]
            ]
        ),
    )
    for name in ["language", "intent", "extra"]:
        f = "intent" if name == "extra" else name
        sl = slice(31, None) if name == "extra" else slice(1, 31)
        v = read(f)[sl]
        native = read(f + "_native")[sl]
        d = {}
        for g in ["X", "", "S", "I", "N"]:
            ds = [r["raw"] for r in v if r["goal"] == g]
            d[g or "lift"] = sum(
                (
                    match(decode(z), g)
                    if name == "language"
                    else z == dict(X="搬", I="观", S="停", N="拒").get(g, "提")
                )
                for z in ds
            )
        s[name] = dict(
            n=len(v),
            passed=sum(d.values()),
            detail=d,
            ms=data([z["ms"] for z in native]),
        )
    for tag in ["load", "paired/load"]:
        v = read(tag)
        assert len(v) == 12
        for key in sorted(set((x["mode"], x["cap"], x.get("compact", 0)) for x in v)):
            a = [x for x in v if (x["mode"], x["cap"], x.get("compact", 0)) == key]
            assert len(a) == 3 and all(
                len(x["frames"]) + x["skipped"] == 180 for x in a
            )
            fs = [f[2] for x in a for f in x["frames"]]
            s[tag + str(key)] = dict(
                ms=data([x["ms"] for x in a]),
                by_deadline=round(100 * sum(t <= 100 / 3 for t in fs) / 540, 2),
                skip=540 - len(fs),
                age=data(fs),
                rss_mib=round(st.mean(x["rss_kib"] for x in a) / 1024, 1),
                pause=sum(x["speech"] == "暂停" for x in a),
            )
    (out / "metrics.json").write_text(json.dumps(s, indent=2), encoding="utf8")
    return s


if __name__ == "__main__":
    for k, v in metrics().items():
        print(k, v)
