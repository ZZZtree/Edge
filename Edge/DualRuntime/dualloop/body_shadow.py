"""Shadow recommendations by default, live resource checks when active."""

from __future__ import annotations

from time import monotonic_ns

from .body_gate import SkillRequirement
from .contracts import Admission, HandState, RequestSpec, StateSnapshot


class BodyShadow:
    def __init__(self, world, gate, control, telemetry=None):
        self.world = world
        self.gate = gate
        self.control = control
        self.telemetry = telemetry
        self.seq = 0
        self.current: str | None = None
        self.active = not getattr(getattr(getattr(control.e,"policy",None),"flags",None),"shadow",True)
        self.spec = None
        self.world_id = "scene:"+str(id(world))
        self.versions = dict(getattr(world,"read_versions",{}))
        self.versions.setdefault("target",int(getattr(control,"rev",0)))
        self.counts = {"requests": 0, "allow": 0, "wait": 0, "other": 0}

    def _requirement(self, request):
        """Derive a shadow requirement if no config supplied one yet."""
        if request.skill not in self.gate.requirements:
            self.gate.requirements[request.skill] = SkillRequirement(
                request.skill,
                resources=tuple(request.resources),
            )

    def _hands(self, request, data=None):
        left, right = HandState(), HandState()
        if data is None:
            return left, right
        try:
            target = self.world.m.body(self.world.obj).name
            contacts = self.world.robot.contacts(data)
        except Exception:
            return left, right

        def occupied(side):
            return any(
                target in pair
                and any(name.startswith(side + "_") for name in pair)
                for pair in contacts
            )

        if occupied("l"):
            left = HandState(occupied=True, held_id=None, fresh=True)
        if occupied("r"):
            right = HandState(occupied=True, held_id=None, fresh=True)
        return left, right

    def _state(self, request, data=None) -> StateSnapshot:
        engine_state = getattr(getattr(self.control, "e", None), "state", None)
        observed = tuple(getattr(engine_state, "observed", ()) or ())
        left, right = self._hands(request, data)
        return StateSnapshot(
            task_id=str(getattr(self.control, "id", "task")),
            revision=int(getattr(engine_state, "revision", 0) or 0),
            world_id=self.world_id,
            branch_id=getattr(self.control,"branch_id","main"),
            read_versions={"target":int(getattr(engine_state,"revision",0)),**getattr(self.world,"read_versions",{})},
            phase=str(getattr(engine_state, "phase", getattr(request,"skill","unknown"))),
            phase_seq=self.seq,
            target_id=str(getattr(self.world, "i", "")),
            target_rev=int(getattr(engine_state, "revision", 0) or 0),
            observed_ns=(
                getattr(self.control,"observed_ns",None)
                if observed
                else None
            ),
            target_pose=observed[:3] if len(observed) >= 3 else None,
            left=left,
            right=right,
            preconditions={
                "fresh:camera": bool(observed),
                "fresh:joint": data is not None and hasattr(data,"qpos"),
                "target_visible": bool(observed),
            },
        )

    def on_plan(self, request, data=None):
        """Called by Watch.plan just after a skill phase is entered."""
        self.seq += 1
        self._requirement(request)
        if not self.active:
            self.close()
        spec = RequestSpec(
            request_id=(f"task:{self.world_id}:{self.control.id}" if self.active else str(request.id)),
            write_set=tuple(request.resources)+(f"object:{self.world.i}",),
            deadline_ns=int(self.control.until*1e9) if self.active else None,
            kind=request.skill,
            read_versions=self.versions if self.active else {},
            side=getattr(request, "side", None),
        )
        # motion Request.deadline is simulation seconds; leave the
        # wall-clock deadline unset rather than comparing different clocks.
        state = self._state(request, data)
        decision = self.gate.acquire(spec, state, now_ns=monotonic_ns())
        if self.active and decision.kind is Admission.ALLOW:
            self.current=spec.request_id
            self.spec=spec
            decision=self.recheck(data)
        self.counts["requests"] += 1
        if decision.kind is Admission.ALLOW:
            self.counts["allow"] += 1
            self.current = spec.request_id
        elif decision.kind is Admission.WAIT:
            self.counts["wait"] += 1
        else:
            self.counts["other"] += 1
        if self.telemetry is not None:
            self.telemetry.emit(
                "body_admission" if self.active else "body_shadow",
                request_id=spec.request_id,
                skill=spec.kind,
                side=spec.side,
                decision=decision.kind.value,
                reason=decision.reason,
                blocking_resource=decision.blocking_resource,
                wake_event=decision.wake_event,
                left_occupied=state.left.occupied,
                right_occupied=state.right.occupied,
                counts=dict(self.counts),
                phase_seq=self.seq,
            )
        return decision

    def recheck(self,data):
        self.control.check()
        return self.gate.commit(self.spec,self._state(self.spec,data),now_ns=monotonic_ns())

    def close(self) -> None:
        if self.current is not None:
            self.gate.release(self.current)
            self.current = None
