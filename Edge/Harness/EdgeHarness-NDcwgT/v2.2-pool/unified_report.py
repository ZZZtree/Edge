"""Audit coupled runtime traces and compare paired simulation trials."""

from multi_report import read, write, span, col, mean, pct, samples
from transfer import CASES, schedule
from pathlib import Path
import json, sys, numpy as np


def audit(root):
    if not __debug__:
        raise RuntimeError("run without -O")
    rows = {
        k: read(root, k)
        for k in "runtime language frames voice heads prime chunks prefill_steps".split()
    }
    logs = samples(root)
    keys = {r["trial"] for r in rows["runtime"]}
    assert keys == {p.stem for p in root.glob("*-?.json")}
    assert all({r["trial"] for r in table} <= keys for table in rows.values())
    assert len(rows["runtime"]) > 0 and len(rows["runtime"]) % 3 == 0
    assert len({x["trial"] for x in rows["runtime"]}) == len(rows["runtime"])
    trials = []
    for rec in rows["runtime"]:
        name = rec["trial"]
        d = json.loads((root / (name + ".json")).read_text())
        m = d["mode"]
        case = next(c for c in CASES if c.name == d.get("scenario", "base"))
        assert m in "XFG" and d["trial"] == name and name.endswith("-" + m)
        t = d["start"]
        a = {k: [r for r in data if r["trial"] == name] for k, data in rows.items()}
        f, q, u = a["frames"], a["language"], a["voice"]
        (h,) = a["heads"]
        (p,) = a["prime"]
        pooled = m != "X"
        assert (
            int(rec["granted"]) == int(rec["returned"]) == d["leases"] == 307 * pooled
        )
        assert (
            int(rec["cpu"]) <= 3
            and int(rec["gpu"]) <= 2
            and int(rec["scratch"]) <= 192 * 2**20
        )
        assert int(rec["copied_bytes"]) == 388800000 * (not pooled)
        assert int(rec["direct_frames"]) == 300 * pooled
        assert (
            int(rec["adaptive"]) == pooled and int(h["projected_pairs"]) == 3 * pooled
        )
        assert int(h["decision_only"]) == (m == "G")
        assert list(col(f, "seq")) == list(range(300))
        assert list(col(q, "index")) == list(col(u, "index")) == [0, 1, 2]
        assert all(r["text"].strip() for r in u)
        assert np.allclose(
            col(f, "due") - t,
            (np.array(schedule(case.cadence)) - 1) * 0.005,
            atol=1e-5,
            rtol=0,
        )
        assert np.all(col(f, "end")[:-8] < col(f, "ready")[8:])
        for data, fields in [
            (f, "due captured ready start end"),
            (q, "sent start first end"),
            (u, "sent start end"),
        ]:
            keys = fields.split()
            for i, j in zip(keys, keys[1:]):
                assert min(span(data, j, i)) >= -0.001
            assert max(col(data, "end")) <= d["finish"] + 0.00001
        assert np.allclose(col(q, "sent"), col(u, "sent"), rtol=0, atol=0.00001)
        assert np.allclose(
            col(q, "sent") - t,
            np.array([1.60, 5.12, 8.40])
            + np.array(d["late_ms"])[[320, 1024, 1680]] / 1000,
            rtol=0,
            atol=0.01,
        )
        assert len(d["gaps"]) == 2399 and len(d["late_ms"]) == 2400
        assert np.allclose(np.diff(d["late_ms"]) + 5, d["gaps"], atol=0.00003)
        assert all(
            int(r["saved"]) == 416
            and len(r["tokens"].split(":")) == (1 if m == "G" else 32)
            for r in q
        )
        assert "".join(r["choice"] for r in q) == d["choices"]
        assert all(
            r["tokens"].split(":")[0] == str(32 + (r["choice"] == "B")) for r in q
        )
        blocks = a["prefill_steps"]
        prime = [r for r in blocks if r["query"] == "-1"]
        ns = list(map(int, col(prime, "n")))
        assert sum(ns) == 416 and list(col(prime, "pos")) == list(
            np.cumsum([0] + ns[:-1])
        )
        assert list(col(a["chunks"], "n")) == (ns if pooled else [])
        assert pooled or ns == [32] * 13
        assert (
            len(blocks) == len(prime) + 9
            and sum(col(blocks, "state_only")) == len(prime) + 6
        )
        for i in range(3):
            tail = [r for r in blocks if r["query"] == str(i)]
            assert (
                list(col(tail, "pos")) == [416, 448, 480]
                and list(col(tail, "n")) == [32] * 3
            )
        assert t < float(p["start"]) < float(p["end"]) <= float(q[0]["start"])
        assert [v[0] for v in d["used"]] == case.waypoints(d["choices"][0]) + [
            case.target(d["choices"][1])
        ]
        if case.name != "base":
            assert tuple(d["prompts"]) == case.prompts and case.height == d["height_mm"]
            assert d["expected"] == case.expected and case.cadence == d["cadence"]
            assert d["target_mm"] == d["origin_mm"] + case.target(d["choices"][1])
        assert d["invalidated"] == int(d["choices"][1] != case.planned)
        telemetry = [s for s in logs if t <= s["t"] < t + 12]
        assert len(telemetry) >= 80 and np.all(np.isfinite(col(f, "score")))
        trials.append(
            dict(
                name=name,
                m=m,
                case=case.name,
                d=d,
                f=f,
                q=q,
                u=u,
                s=telemetry,
                rec=rec,
                ns=ns,
                ok=d["success"] and d["choices"] == case.expected,
                expected=case.expected,
                prime=sum(col(prime, "ms")),
                ready=(float(p["end"]) - t) * 1000,
            )
        )
    for i in range(0, len(trials), 3):
        batch = trials[i : i + 3]
        assert {v["m"] for v in batch} == set("XFG") and len(
            {v["case"] for v in batch}
        ) == 1
        assert len({v["name"].split("-")[0] for v in batch}) == 1
        ref = next(v for v in batch if v["m"] == "X")
        for v in batch:
            v["labels"] = int(sum(col(v["f"], "label") != col(ref["f"], "label")))
            v["identical"] = sum(
                x["tokens"] == y["tokens"] for x, y in zip(v["q"], ref["q"])
            )
            v["asr"] = sum(x["text"] == y["text"] for x, y in zip(v["u"], ref["u"]))
            v["same_path"] = v["d"]["used"] == ref["d"]["used"]
            print(
                v["name"],
                v["case"],
                v["ok"],
                v["d"]["choices"],
                v["d"]["landing_mm"],
                round(v["prime"]),
                pct(span(v["f"], "end", "due")),
                mean(span(v["q"], "first", "sent")),
            )
    return trials


def metrics(batch):
    def allrows(k):
        return [i for v in batch for i in v[k]]

    def cat(k):
        return np.concatenate([v["d"][k] for v in batch])

    def avg(k):
        return mean([v[k] for v in batch])

    f, q, u, s = map(allrows, ["f", "q", "u", "s"])
    t = span(f, "end", "due")
    late = cat("late_ms")
    yerr = np.array([abs(v["d"]["actual_y_mm"] - v["d"]["target_mm"]) for v in batch])
    landing = np.array([v["d"]["landing_mm"] for v in batch])
    # The logged radial and y errors are rounded to 0.001 mm.
    xerr = np.sqrt(np.maximum(0, landing**2 - yerr**2))
    gates = np.concatenate(
        [
            (col(v["q"], "first") - v["d"]["start"]) * 1000 - [3500, 7300, 9500]
            for v in batch
        ]
    )
    return dict(
        mode=batch[0]["m"],
        runs=len(batch),
        ok=sum(v["ok"] for v in batch),
        correct=sum(
            x == y for v in batch for x, y in zip(v["expected"], v["d"]["choices"])
        ),
        same_path=sum(v["same_path"] for v in batch),
        labels=sum(v["labels"] for v in batch),
        asr=sum(v["asr"] for v in batch),
        same_text=sum(v["identical"] for v in batch),
        prime=avg("prime"),
        ready=avg("ready"),
        ttft=mean(span(q, "first", "sent")),
        max_ttft=pct(span(q, "first", "sent"), 100),
        retire=mean(span(q, "end", "sent")),
        post=mean(span(q, "end", "first")),
        gate_miss=int(sum(gates > 0)),
        margin=round(float(-max(gates)), 2),
        vision=pct(t),
        miss=int(sum(t > 40)),
        rate=mean((t > 40) * 100),
        frames=len(t),
        first40=pct(t.reshape(-1, 300)[:, :40]),
        rest=pct(t.reshape(-1, 300)[:, 40:]),
        service=mean(span(f, "end", "start")),
        voice=mean(span(u, "end", "sent")),
        gap=pct(cat("gaps")),
        worst=pct(cat("gaps"), 100),
        late=int(sum(late > 5)),
        feedback=sum(v["d"]["feedback"] for v in batch),
        landing=mean(landing),
        strict=sum(v["ok"] and v["d"]["landing_mm"] < 10 for v in batch),
        dx=mean(xerr),
        dy=mean(yerr),
        height=max(v["d"]["height_error_mm"] for v in batch),
        error=max(v["d"]["tracking_mm"] for v in batch),
        leases=sum(int(v["rec"]["returned"]) for v in batch),
        contended=sum(int(v["rec"]["contended"]) for v in batch),
        copies=mean([int(v["rec"]["copied_bytes"]) / 1e6 for v in batch]),
        cpu=mean(col(s, "cpu")),
        gpu=mean(col(s, "gpu")),
        emc=mean(col(s, "emc")),
        ram=pct(col(s, "ram"), 100),
        samples=len(s),
    )


def report(base, held, probe, out):
    out.mkdir(parents=True, exist_ok=True)
    b, h = audit(base), audit(held)
    assert all(v["case"] == "base" for v in b)
    assert len(h) == 3 * len(b) and all(
        sum(v["case"] == c.name for v in h) == len(b) for c in CASES[1:]
    )
    assert {v["case"] for v in h} == {c.name for c in CASES[1:]}
    cases = []
    for key in ["base", "transfer", "reverse", "slip", "jitter"]:
        data = h if key == "transfer" else [v for v in b + h if v["case"] == key]
        for m in "XFG":
            cases.append(
                dict(scenario=key, **metrics([v for v in data if v["m"] == m]))
            )
    write(out, "summary", cases)
    details = [
        dict(
            scenario=v["case"],
            trial=v["name"],
            actual=v["d"]["choices"],
            expected=v["expected"],
            mu=v["d"].get("contact_mu", 1),
            chunks="+".join(map(str, v["ns"])),
            **metrics([v])
        )
        for v in b + h
    ]
    write(out, "trials", details)
    intents = read(probe, "intent")
    x, g = ([r for r in intents if int(r["head"]) == k] for k in range(2))
    assert len(x) == len(g) == 24
    from intent_cases import PAIRS

    pairs = []
    for i, (l, r) in enumerate(zip(x, g)):
        kind, a, bb = PAIRS[i // 2]
        assert (
            l["text"] == r["text"] == [a, bb][i % 2]
            and l["expected"] == r["expected"] == "AB"[i % 2]
        )
        pairs.append(
            [
                kind,
                l["text"],
                l["expected"],
                l["action"],
                r["action"],
                round(float(r["margin"]), 3),
            ]
        )
    print(
        "Probe",
        [
            (
                sum(z[k] == z[2] for z in pairs),
                sum(
                    all(z[k] == z[2] for z in pairs[i : i + 2]) for i in range(0, 24, 2)
                ),
            )
            for k in [3, 4]
        ],
    )
    payload = json.dumps(
        dict(rows=cases, details=details, pairs=pairs, tasks=[vars(c) for c in CASES]),
        ensure_ascii=False,
        allow_nan=False,
    )
    html = Path(__file__).with_name("unified.html").read_text(encoding="utf8")
    (out / "Unified.html").write_text(
        html.replace("/*DATA*/", payload.replace("<", "\\u003c")), encoding="utf8"
    )


if __name__ == "__main__":
    if len(sys.argv) == 5:
        report(*map(Path, sys.argv[1:]))
    else:
        for root in sys.argv[1:]:
            audit(Path(root))
