"""Two bounded lanes, one exclusive simulator, asynchronous telemetry."""

from dataclasses import dataclass, replace, asdict
from concurrent.futures import Future
from queue import Queue, Full, Empty
from threading import Thread, Condition, Lock
from time import monotonic as now
from .skills import registry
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

    def emit(self, event, **kw):
        self.e.emit(self.id, event, **kw)

    def check(self):
        if self.e.state.revision != self.rev:
            raise Stale("cancelled")
        if now() > self.until:
            raise Stale("deadline")

    def phase(self, s):
        with self.e.cv:
            self.check()
            self.e.state = replace(self.e.state, active=self.id, phase=s, stamp=now())
            self.emit("phase", name=s)
            self.e.cv.notify_all()

    def observe(self, o):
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
    def __init__(self, brain, execute, capacity=8):
        self.reg = registry()
        self.model_lock = Lock()
        self.brain, self.execute = brain, execute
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
                    with self.model_lock:
                        c.check()
                        raw = self.brain(req)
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
                        with self.model_lock:
                            c.check()
                            raw = self.brain(req)
                        c.check()
                        c.emit("reconsider", raw=raw)
                        if raw == before.translate(str.maketrans("握捏", "捏握")):
                            c.bind(raw)
                            c.emit("replace_grip", previous=before)
                            old = r
                            r = self.execute(c)
                            r["previous"] = old
                            c.check()
                self.finish(c, "done" if r["ok"] else "failed", result=r)
            except Exception as err:
                self.finish(c, str(err) or type(err).__name__)
            finally:
                with self.cv:
                    self.state = State(revision=self.state.revision, stamp=now())
                    self.cv.notify_all()

    def close(self):
        with self.cv:
            self.closed = True
        self.waiting.put(None)
        for t in self.threads:
            t.join()
