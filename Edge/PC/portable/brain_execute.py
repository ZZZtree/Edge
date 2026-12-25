"""Commit after a sensor-based rehearsal. Audit labels are recorded but never fed back."""

from brain_trial import *
from brain_stack import Memory, read, decode, match, command, run, group
from statistics import median


def handle_voice(m, text):
    if text in ("暂停", "取消任务", "停止动作"):
        m.change(text)
        return "cancel_pending"
    if text == "只观察":
        return "observe"
    if text in ("拿起来保持不动", "把红色物体抓起来向右移动十厘米"):
        m.change(text)
        return "plan"
    return "clarify"


def route(m, code, obs, goal):
    if not match(code, goal):
        return None
    if len(code) == 1:
        return code
    code = code.removeprefix("I")
    hint = m.recall(obs)
    return code[:2] + (hint or code[2]) + code[3:]


def execute(m, b, r, reply, goal="X", interrupt=None):
    stamp = m.change(goal)
    t = now()
    obs = m.see(b.observe(b.d), t)
    if not obs:
        return dict(error="not visible")
    code = decode(reply)
    if code.startswith("I") and len(code) > 1:
        obs = b.observe(b.d)
        if not obs:
            return dict(error="lost")
    plan = route(m, code, obs, goal)
    if not plan or len(plan) == 1:
        return dict(error="no motion", plan=plan)
    out = dict(
        plan=plan,
        raw=reply,
        attempts=[],
        hint=m.recall(obs),
        visible=obs,
        committed=False,
    )
    for _ in range(2):
        check = Program(b, obs, plan).test()
        out["attempts"].append(check)
        m.short.append((plan, check["reason"]))
        if interrupt:
            handle_voice(m, interrupt)
        if not m.fresh(stamp):
            out["cancelled"] = True
            break
        if check["accept"]:
            out["before_commit_ms"] = (now() - t) * 1000
            out["result"] = Program(b, obs, plan).test(commit=True)
            out["committed"] = True
            break
        obs = b.observe(b.d)
        if not obs:
            break
        plan = plan[:2] + ("A" if plan[2] == "B" else "B") + plan[3:]
    out["wall_ms"] = (now() - t) * 1000
    return out


def scenarios(new=False):
    if not new:
        return [r for r in read("filtered") if r["n"] >= 6]
    for i, dim in enumerate(
        [(22, 76), (26, 98), (34, 88), (61, 101), (30, 120), (48, 83)], 30
    ):
        sizes[i] = dim
    return [
        dict(i=i, n=n, pose=pose(i, n)) for i in range(30, 36) for n in (10, 11, 12, 14)
    ]


def test(new=False):
    m = Memory(OUT / "experience.db")
    m.activate(2)
    cases = scenarios(new)
    if new:
        req = []
        for r in cases:
            b = RGBBench(r["i"])
            b.reset(r)
            b.seed = r["n"] * 100 + r["i"]
            try:
                r["obs"] = b.observe(b.d)
                req.append(
                    dict(text=command(r, "short"), goal="X", key=[r["i"], r["n"]])
                )
            finally:
                b.close()
        run([dict(text="只观察", goal="I")] + req, "novel")
    plans = (
        read("novel")[1:] if new else [x for x in read("plans") if x["mode"] == "short"]
    )
    assert len(plans) == len(cases)
    with (OUT / ("unseen.jsonl" if new else "execution.jsonl")).open("w") as f:
        for r, z in zip(cases, plans):
            i, n = r["i"], r["n"]
            assert z["key"] == [i, n]
            b = RGBBench(i)
            b.seed = n * 100 + i
            b.reset(r)
            try:
                assert command(dict(obs=b.observe(b.d)), "short") == z["text"]
                extra = {}
                if new:
                    extra["options"] = {
                        k: Program(b, r["obs"], "PD" + k + "LXH").test() for k in "AB"
                    }
                    extra["dim"] = sizes[i]
                x = execute(m, b, r, z["raw"])
                print(
                    json.dumps(
                        dict(key=[i, n], pose=r["pose"], source=z, **extra, **x)
                    ),
                    file=f,
                    flush=True,
                )
                print(
                    i,
                    n,
                    x.get("plan"),
                    x.get("committed"),
                    x.get("result", {}).get("audit_ok"),
                    flush=True,
                )
            finally:
                b.close()


if __name__ == "__main__":
    test("--new" in sys.argv)
