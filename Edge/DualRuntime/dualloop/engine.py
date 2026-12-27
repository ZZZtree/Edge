"""Two bounded lanes, one exclusive simulator, asynchronous telemetry."""

from dataclasses import dataclass, replace, asdict
from concurrent.futures import Future
from queue import Queue, Full, Empty
from threading import Thread, Condition, Lock
from time import monotonic as now
from .skills import registry
from .contracts import ReservationKey
from motion.runtime import Request


@dataclass(frozen=True)
class Order:
    seed: int
    text: str
    width: int
    goal: str
    timeout: float = 120


@dataclass(frozen=True)
class State:
    revision: int = 0
    active: int = 0
    phase: str = "idle"
    observed: tuple = ()
    stamp: float = 0


class Stale(Exception):
    pass


class Control:
    def __init__(self, engine, job):
        self.e = engine
        self.id, self.rev, self.order, self.until, self.future = job
        self.goal = self.order.goal
        self.world_id=f"engine:{id(self.e)}:{self.id}"
        self.branch_id="main"
        self.read_versions={}
        self.scratch=None
        self._phase_started_ns = None
        self._phase_seq = 0
        self._forecast_key = None

    def emit(self, event, **kw):
        self.e.emit(self.id, event, **kw)

    def check(self):
        if self.e.state.revision != self.rev:
            raise Stale("cancelled")
        if now() > self.until:
            raise Stale("deadline")

    def phase(self, s):
        plan=None
        with self.e.cv:
            self.check()
            t = now()
            self._phase_seq += 1
            self._release_forecast(int(t * 1e9))
            forecaster = getattr(self.e.policy, "forecaster", None)
            try:
                if (
                    forecaster is not None
                    and self._phase_started_ns is not None
                    and self.e.state.phase not in ("idle", "")
                ):
                    # Passive F history collection; never changes dispatch.
                    forecaster.observe_stage(
                        self.e.state.phase,
                        max(0, int(t * 1e9) - self._phase_started_ns),
                    )
            except Exception as exc:
                forecaster=None
                if self.scratch:self.scratch.disabled=True
                self.emit("forecast_error",reason=str(exc))
            self.e.state = replace(self.e.state, active=self.id, phase=s, stamp=now())
            self._phase_started_ns = int(t * 1e9)
            self.emit("phase", name=s)
            try:
                if forecaster is not None:
                    flags = getattr(self.e.policy, "flags", None)
                    mode = getattr(flags, "forecast", 0)
                    next_stage = forecaster.config.next_stage.get(s)
                    if self.scratch and s=="lift" and self.goal!="右":
                        next_stage="hold"
                    if mode and next_stage:
                        plan = forecaster.predict(
                            s,
                            next_stage,
                            phase_started_ns=self._phase_started_ns,
                            now_ns=int(t * 1e9),
                            mode=mode,
                        )
                        # Live work is scheduled outside the engine lock.
                        self.emit("forecast_preview", next=next_stage, plan=asdict(plan))
                        reservations = getattr(self.e.policy, "reservations", None)
                        if self.scratch is None and reservations is not None and plan.should_prepare:
                            key = ReservationKey(
                                "engine:" + str(id(self.e)),
                                "main",
                                str(self.id),
                                self.rev,
                                self._phase_seq,
                                (),
                                next_stage,
                            )
                            reservations.reserve(
                                key, now_ns=int(t * 1e9), ttl_ns=None
                            )
                            self._forecast_key = key
            except Exception as exc:
                plan=None
                if self.scratch:self.scratch.disabled=True
                self.emit("forecast_error",reason=str(exc))
            self.e.cv.notify_all()

        if self.scratch is not None:
            try:
                self.scratch.phase(s,plan)
            except Exception as exc:
                self.scratch.disabled=True
                self.emit("forecast_error",reason=str(exc))

    def _release_forecast(self, now_ns: int) -> None:
        reservations = getattr(getattr(self.e, "policy", None), "reservations", None)
        if reservations is not None and self._forecast_key is not None:
            reservations.release(self._forecast_key, now_ns=now_ns)
            self._forecast_key = None

    def observe(self, o):
        self.observed_ns = int(now()*1e9)
        with self.e.cv:
            self.check()
            self.e.state = replace(
                self.e.state,
                observed=tuple(o["xyz"]) + (o["width"], o["yaw"]),
                stamp=now(),
            )
            self.emit("observation", values=self.e.state.observed)

    def bind(self, code):
        raw = code
        if code.endswith("升") and self.goal == "持":
            code += "持"
        if code.endswith("右持") and self.goal == "右":
            code = code[:-1]
        self.emit("plan", raw=raw, code=code)
        self.nodes = self.e.reg.compile(code, self.goal)
        self.code = code
        self.hand = "B" if "捏" in code else "A"

    def requests(self):
        names = []
        for n in self.nodes:
            if n.token in "盒盘立":
                break
            names.append("close" if n.token in "握捏" else n.id)
        if names[-1] != "hold":
            names.append("hold")
        return [
            Request(
                s,
                s,
                "r",
                (),
                deps=(names[i - 1],) if i else (),
                resources=("table", "r:arm", "r:hand"),
            )
            for i, s in enumerate(names)
        ]


class Engine:
    def __init__(self, brain, execute, capacity=8, telemetry=None, policy=None, on_motion_close=None, after_motion=None):
        self.after_motion = after_motion
        self.on_motion_close = on_motion_close
        self.reg = registry()
        self.model_lock = Lock()
        self.brain, self.execute = brain, execute
        # Optional PRBF JSONL sink.  None is the byte-for-byte baseline path;
        # the pre-existing in-memory self.events remains unchanged.
        self.telemetry = telemetry
        # Policies remain off unless explicitly enabled.
        self.policy = policy
        self.dispatch = None
        if getattr(policy,"router",None) is not None and not policy.flags.shadow:
            from .dispatch import Dispatch
            self.dispatch = Dispatch(self)
        self.cv = Condition()
        self.state = State()
        self.events = []
        self.subs = []
        self.seq = 0
        self.closed = False
        self.start = now()
        self.waiting = Queue(capacity)
        self.ready = Queue(capacity)
        self.threads = [Thread(target=f, daemon=True) for f in (self.plan, self.motion)]
        for t in self.threads:
            t.start()

    def subscribe(self, n=256):
        q = Queue(n)
        with self.cv:
            self.subs.append(q)
        return q

    def emit(self, j, event, **kw):
        with self.cv:
            msg = dict(
                id=j, event=event, ms=round((now() - self.start) * 1000, 2), **kw
            )
            self.events.append(msg)
            for q in self.subs:
                try:
                    q.put_nowait(msg)
                except Full:
                    try:
                        q.get_nowait()
                    except Empty:
                        pass
                    q.put_nowait(msg)
            if self.telemetry is not None:
                payload = {k: v for k, v in msg.items() if k != "event"}
                self.telemetry.emit(
                    "engine", scheduler_event=msg["event"], **payload
                )

    def cancel(self):
        with self.cv:
            self.state = replace(self.state, revision=self.state.revision + 1)
            self.emit(0, "cancel", revision=self.state.revision)
            for q in (self.waiting, self.ready):
                while True:
                    try:
                        c = q.get_nowait()
                    except Empty:
                        break
                    self.finish(c, "cancelled")
            self.cv.notify_all()

    def submit(self, order, replace_old=False):
        with self.cv:
            if self.closed:
                raise RuntimeError("closed")
            if replace_old:
                self.cancel()
            self.seq += 1
            c = Control(
                self,
                (self.seq, self.state.revision, order, now() + order.timeout, Future()),
            )
            self.emit(c.id, "submit", order=asdict(order))
            try:
                self.waiting.put_nowait(c)
            except Full:
                self.finish(c, "overload")
            return c.future

    def finish(self, c, status, **kw):
        with self.cv:
            if c.rev != self.state.revision:
                status = "cancelled"
            elif now() > c.until:
                status = "deadline"
            c.emit("result", status=status)
            c.future.set_result(dict(id=c.id, status=status, **kw))
            return status

    def infer(self,c,req,repair=False):
        if self.dispatch is not None:
            return self.dispatch.call(c,req,repair)
        with self.model_lock:
            c.check()
            return self.brain(req)

    def plan(self):
        while (c := self.waiting.get()) is not None:
            try:
                with self.cv:
                    while self.state.phase in ("descend", "close"):
                        c.check()
                        self.cv.wait(0.025)
                    c.check()
                    c.emit("planning", during=self.state.phase)
                o = c.order
                req = self.reg.prompt(o.text, o.width)
                for attempt in range(2):
                    c.check()
                    raw = self.infer(c,req,bool(attempt))
                    c.check()
                    try:
                        c.bind(raw)
                        break
                    except ValueError as err:
                        if attempt or raw in ("停", "缺"):
                            raise
                        c.emit("escalate", reason=str(err))
                        req["text"] += (
                            "。上次计划未通过检查，请重新规划，末步必须是" + o.goal
                        )
                c.emit("ready")
                self.ready.put(c)
            except Exception as err:
                self.finish(c, str(err) or type(err).__name__)
        self.ready.put(None)

    def motion(self):
        while (c := self.ready.get()) is not None:
            try:
                c.phase("starting")
                r = self.execute(c)
                c.check()
                if not r["ok"]:
                    c.phase("reassess")
                    trace = r.get("trace", [])
                    reason = trace[-1]["reason"] if trace else r["stage"]
                    if trace and trace[-1].get("post"):
                        reason = trace[-1]["post"][-1]
                    c.emit("needs_brain", reason=reason)
                    if r["stage"] == "grasp" and reason not in (
                        "target_lost",
                        "lost_visual",
                        "target_changed",
                    ):
                        before = c.code
                        req = self.reg.prompt(c.order.text, c.order.width)
                        req[
                            "text"
                        ] += f"。预演{before}失败，原因{reason}。只允许改变手势，无法修正回复缺。"
                        raw = self.infer(c,req,True)
                        c.check()
                        c.emit("reconsider", raw=raw)
                        if raw == before.translate(str.maketrans("握捏", "捏握")):
                            c.bind(raw)
                            c.emit("replace_grip", previous=before)
                            old = r
                            r = self.execute(c)
                            r["previous"] = old
                            c.check()
                outcome="done" if r["ok"] else r.get("admission","failed").lower()
                final_status = self.finish(c,outcome,result=r)
                if self.after_motion and final_status == outcome:
                    try:
                        self.after_motion(c, r)
                    except Exception as exc:
                        c.emit("prefetch_error", reason=str(exc))
            except Exception as err:
                self.finish(c, str(err) or type(err).__name__)
            finally:
                with self.cv:
                    self.state = State(revision=self.state.revision, stamp=now())
                    self.cv.notify_all()
                c._release_forecast(int(now() * 1e9))

        if self.on_motion_close:
            self.on_motion_close()

    def close(self):
        with self.cv:
            self.closed = True
        self.waiting.put(None)
        for t in self.threads:
            t.join()
