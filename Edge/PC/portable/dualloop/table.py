from crowded import *
from motion.runtime import Request


def run_one(b, action, policy, ctl, record=None, log=lambda x: None):
    t = time.monotonic()
    initial = b.d
    others = initial.xpos[b.other].copy()
    result = dict(
        ok=False, trace=[], grasp=False, peak_mm=0, final_mm=0, stage="vision"
    )
    try:
        frames = b.capture(initial)
        o = detect(frames, b.seed, 0.255, True)
        if not o or not o["flat"]:
            return result
        if getattr(b, "refine", None):
            o = b.refine(frames, o)
        if getattr(b, "remember", False):
            b.anchor = o["xyz"]
            b.track = (initial.time, b.anchor)
        result["obs"] = o
        ctl.observe(o)
        if ctl.goal == "观":
            result.update(ok=True, stage="observed")
            return result
        k = configure(b, o, 2, hand=ctl.hand)
        result["hand"] = k
        b.carry_requested = action == "右移"

        def save(stage, d):
            if stage == "reset":
                result["peak_mm"] = 0
            elif b.other:
                result["peak_mm"] = max(
                    result["peak_mm"],
                    float(
                        np.max(np.linalg.norm(d.xpos[b.other] - others, axis=1)) * 1000
                    ),
                )
            ctl.check()
            if record:
                record(stage, d)

        class Watch(Servo):
            def run(self, original):
                nodes = ctl.requests()
                if [x.skill for x in nodes] != [x.skill for x in original]:
                    raise ValueError("incompatible servo sequence")
                outcome = super().run(nodes)
                ctl.emit("node_results", status=outcome["status"])
                return outcome

            def plan(self, r, start):
                ctl.phase(r.skill)
                return super().plan(r, start)

            def step(self, d, q):
                super().step(d, q)
                if len(self.timings) % 33 == 0:
                    save(self.stage, d)

        result["stage"] = "grasp"
        for v, elbow in options(b, o, k, action, policy):
            b.d = initial
            if getattr(b, "remember", False):
                b.track = (initial.time, b.anchor)
            b.elbow_search = elbow
            ctl.phase("preview")
            save("reset", initial)
            r = attempt(b, o, v, True, hand=k, carry=b.carry_requested, servo=Watch)
            row = dict(
                param=list(v),
                elbow=elbow,
                reason=r["reason"],
                audit=bool(r["audit_ok"]),
                delta=r["delta"],
                post=[],
            )
            result["trace"].append(row)
            ctl.emit("preview", reason=row["reason"], audit=row["audit"])
            log(
                f"候选 {len(result['trace'])} · "
                + (
                    r["reason"]
                    if r["reason"] != "ok" or r["audit_ok"]
                    else "audit_failed"
                )
            )
            if not (r["accept"] and r["audit_ok"]):
                continue
            result["grasp"] = True
            result["stage"] = "placement"
            ctl.phase(action)
            save("held", b.d)
            for param in (
                [-45, -30, 0, 20]
                if action == "立放"
                else ([75, 62] if k == "B" else [20, 40])
            ):
                save("retry", b.d)
                if action in ACTIONS[:2]:
                    status, d = "ok", b.d
                elif action == "立放":
                    x, y = b.bins["盘"][:2]
                    src = b.objects[b.i]
                    ret = trial(
                        b, 1, param, (x - src[0]) / 1000, save, (y - src[1] - 2) / 1000
                    )
                    if isinstance(ret, str):
                        row["post"].append(ret)
                        continue
                    status, d = ret
                else:
                    status, d = transfer(
                        b, "盒" if action == "入盒" else "盘", 0, save, param
                    )
                row["post"].append(status)
                if status != "ok":
                    continue
                drift = (
                    float(
                        np.max(np.linalg.norm(d.xpos[b.other] - others, axis=1)) * 1000
                    )
                    if b.other
                    else 0.0
                )
                result["final_mm"] = drift
                if max(drift, result["peak_mm"]) > 5:
                    row["post"].append("neighbor_displaced")
                    continue
                result.update(
                    ok=True,
                    stage="done",
                    end=((d.xpos[b.obj] - T) * 1000).round(2).tolist(),
                )
                save("end", d)
                return result
        return result
    finally:
        b.d = initial
        result["sec"] = round(time.monotonic() - t, 3)
