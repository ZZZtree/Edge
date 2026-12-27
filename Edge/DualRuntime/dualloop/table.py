import os
from crowded import *
from motion.runtime import Request
from .contracts import Admission
from .settling import confirm

class Blocked(Exception):
    def __init__(self,decision):
        self.decision=decision

def require(decision):
    if decision.kind is not Admission.ALLOW:
        raise Blocked(decision)


def run_one(b, action, policy, ctl, record=None, log=lambda x: None):
    t = time.monotonic()
    initial = b.d
    others = initial.xpos[b.other].copy()
    shadow = None
    body_shadow = None
    original_observe = None
    original_hook = getattr(b, "prbf_prepare_observer", None)
    runtime_policy = getattr(getattr(ctl, "e", None), "policy", None)
    perception = (
        getattr(runtime_policy, "perception", None)
        if runtime_policy is not None
        else None
    )
    if perception is not None:
        from .perception_shadow import PerceptionShadow

        shadow = PerceptionShadow(
            b,
            perception,
            detect_fn=detect,
            telemetry=getattr(ctl.e, "telemetry", None),
            control=ctl,
        )
        # raw_pose.prepare observes raw frames through this attribute, before
        # its color/geometry segmentation.  Marked/PC paths simply never call
        # the hook, so their shadow evidence is collected just before detect.
        b.prbf_prepare_observer = shadow.pre_segment
    body = getattr(runtime_policy, "body", None) if runtime_policy is not None else None
    if body is not None:
        from .body_shadow import BodyShadow

        body_shadow = BodyShadow(
            b,
            body,
            ctl,
            telemetry=getattr(getattr(ctl, "e", None), "telemetry", None),
        )
    result = dict(
        ok=False, trace=[], grasp=False, peak_mm=0, final_mm=0, stage="vision"
    )
    if getattr(runtime_policy,"forecaster",None) and not runtime_policy.flags.shadow:
        from .workspace import Workspace
        ctl.world_id="scene:"+str(id(b))
        ctl.scratch = Workspace(ctl)
        b.prbf_workspace=ctl.scratch
    try:
        events = getattr(b, "object_events", None)
        if events is not None and runtime_policy is None and not hasattr(b, "refine"):
            frames, o = events.observe(b, ctl.rev, detect)
            events.log("input_ready", target=b.i)
        else:
            frames = b.capture(initial)
            o = detect(frames, b.seed, 0.255, True)
        if not o or not o["flat"]:
            return result
        if getattr(b, "refine", None):
            o = b.refine(frames, o)
        if shadow is not None:
            shadow.record_initial(frames, o)
        if getattr(b, "remember", False):
            b.anchor = o["xyz"]
            b.track = (initial.time, b.anchor)
        result["obs"] = o
        ctl.observe(o)
        if hasattr(ctl,"read_versions"):
            ctl.read_versions=dict(getattr(b,"read_versions",{}))
            ctl.read_versions["target"]=ctl.rev
        if ctl.goal == "观":
            result.update(ok=True, stage="observed")
            return result
        if body_shadow is not None and body_shadow.active:
            require(body_shadow.on_plan(ctl.requests()[0], initial))
        k = configure(b, o, 2, hand=ctl.hand)
        result["hand"] = k
        b.carry_requested = action == "右移"
        if shadow is not None:
            original_observe = b.observe
            b.observe = shadow.observe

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
            if runtime_policy and runtime_policy.forecaster and stage in ("transport","lower","release","retreat","settle","verify"):
                if ctl.e.state.phase!=stage:ctl.phase(stage)
            if record:
                record(stage, d)

        class Watch(Servo):
            stream_audit = getattr(b, "stream_audit", os.getenv("EDGE_STREAM_AUDIT") == "1")

            def test(self, *args, **kwargs):
                verdict = super().test(*args, **kwargs)
                if hasattr(b, "audit_profile"):
                    b.audit_profile.append(
                        (self.audit.samples, len(self.audit.tail)) if self.stream_audit
                        else (len(self.audit), len(self.audit))
                    )
                return verdict

            def run(self, original):
                nodes = ctl.requests()
                if [x.skill for x in nodes] != [x.skill for x in original]:
                    raise ValueError("incompatible servo sequence")
                outcome = super().run(nodes)
                ctl.emit("node_results", status=outcome["status"])
                return outcome

            def plan(self, r, start):
                ctl.phase(r.skill)
                if body_shadow is not None:
                    decision = body_shadow.on_plan(r, data=getattr(self, "d", None))
                    if body_shadow.active:
                        require(decision)
                return super().plan(r, start)

            def playback(self,*args,**kwargs):
                ctl.check()
                if body_shadow is not None and body_shadow.active:
                    require(body_shadow.recheck(self.d))
                return super().playback(*args,**kwargs)

            def step(self, d, q):
                super().step(d, q)
                if len(self.timings) % 33 == 0:
                    save(self.stage, d)

        result["stage"] = "grasp"
        choices = options(b, o, k, action, policy)
        if hasattr(ctl, "select_candidates"):
            choices = ctl.select_candidates(b, o, k, choices)
        for v, elbow in choices:
            started = time.monotonic()
            b.d = initial
            if getattr(b, "remember", False):
                b.track = (initial.time, b.anchor)
            b.elbow_search = elbow
            if shadow is not None:
                shadow.reset_branch()
            ctl.candidate_seq=getattr(ctl,"candidate_seq",0)+1
            ctl.branch_id = "candidate-" + str(ctl.candidate_seq)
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
            if hasattr(ctl, "select_candidates"):
                row["grasp_ms"] = (time.monotonic() - started) * 1000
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
                    if status in ("ok", "moving"):
                        report = {"release": param}
                        row.setdefault("settlement", []).append(report)
                        status = confirm(b, d, "盒" if action == "入盒" else "盘",
                                         status, ctl, save, report, verify, score)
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
                if getattr(b,"commit_preview",False):
                    ctl.check()
                    if body_shadow is not None and body_shadow.active:
                        require(body_shadow.recheck(d))
                    initial=d
                return result
        return result
    except Blocked as exc:
        result.update(ok=False,stage="admission",admission=exc.decision.kind.value,
                      reason=exc.decision.reason,wake_event=exc.decision.wake_event)
        return result
    finally:
        if body_shadow is not None:
            body_shadow.close()
        if getattr(ctl,"scratch",None) is not None:
            ctl.scratch.close()
            ctl.scratch=None
            b.prbf_workspace=None
        if shadow is not None:
            b.prbf_prepare_observer = original_hook
        if original_observe is not None:
            b.observe = original_observe
        b.d = initial
        result["sec"] = round(time.monotonic() - t, 3)
