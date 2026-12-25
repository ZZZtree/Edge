"""MotionRuntime for simulated Marvin. All positions in SI units."""

from dataclasses import dataclass, replace
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter as clock, sleep
import math, copy
import numpy as np
import mujoco as mj
import xml.etree.ElementTree as ET
from motion.marvin import Marvin


@dataclass(frozen=True)
class Request:
    id: str
    skill: str
    side: str
    target: tuple
    deps: tuple = ()
    priority: int = 0
    resources: tuple = ()
    deadline: float = math.inf  # simulation seconds from beginning of batch


class Reject(Exception):
    pass


def fixture(root):
    # Same adjacent shoulder exclusions and arm gains as the whole-arm test.
    for side in "lr":
        ET.SubElement(
            root.find("contact"),
            "exclude",
            body1=side + "_arm_link0",
            body2=side + "_arm_link1",
        )


def smooth(start, end, dt=0.001, limits=(1.6, 5.0, 40.0)):
    distance = float(np.max(abs(end - start)))
    v, a, j = limits
    t = max(
        1.875 * distance / v,
        (5.774 * distance / a) ** 0.5,
        (60 * distance / j) ** (1 / 3),
    )
    n = max(10, math.ceil(t / dt))
    u = np.arange(1, n + 1, dtype=float)[:, None] / n
    return start + (end - start) * u**3 * (10 + u * (-15 + 6 * u))


def stream(path, version, block=50, overlap=True, delay=0):
    # One active chunk and at most one prefetched chunk. Snapshot the epoch on submission.
    epoch = version()

    def produce(i):
        if delay:
            sleep(delay)
        return epoch, i, path[i : i + block].copy()

    def checked(chunk, i):
        rev, offset, frames = chunk
        if rev != version() or i != offset:
            raise Reject("invalidated chunk")
        return frames

    if not overlap:
        for i in range(0, len(path), block):
            yield checked(produce(i), i)
        return
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(produce, 0)
        for i in range(0, len(path), block):
            chunk = future.result()
            if i + block < len(path):
                future = pool.submit(produce, i + block)
            yield checked(chunk, i)


class Runtime:
    def __init__(self, scene=None):
        def setup(root):
            fixture(root)
            if scene:
                scene(root)

        self.a = Marvin(setup)
        m = self.m = self.a.m
        for j in self.a.arm:
            k = m.actuator(m.joint(j).name).id
            m.actuator_gainprm[k, 0] = 400
            m.actuator_biasprm[k, 1:3] = [-400, -22]
            m.dof_armature[m.jnt_dofadr[j]] = 0.03
        self.idx = m.jnt_qposadr[m.actuator_trnid[:, 0]]
        self.dof = m.jnt_dofadr[m.actuator_trnid[:, 0]]
        self.dt = m.opt.timestep
        self.skills = {
            "joint": self.joint,
            "pose": self.pose,
            "finger": self.finger,
            "wrist": self.wrist,
        }
        self.macros = {}
        self.cache = OrderedDict()
        self.revision = 0
        self.reset()

    def register(self, name, handler, composite=False):
        if name in self.macros or name in self.skills:
            raise ValueError("duplicate skill")
        (self.macros if composite else self.skills)[name] = handler

    def expand(self, requests):
        out = []
        for r in requests:
            if r.skill in self.macros:
                nodes = self.macros[r.skill](r)
                if not nodes or nodes[-1].id != r.id:
                    raise Reject("macro needs named terminal")
                out.extend(nodes)
            else:
                out.append(r)
        return out

    def reset(self):
        self.d = mj.MjData(self.m)
        mj.mj_forward(self.m, self.d)
        self.command = self.d.qpos.copy()
        self.events = []
        self.timings = []
        self.hits = 0

    def invalidate(self):
        self.revision += 1
        self.cache.clear()

    def ix(self, s):
        return self.m.jnt_qposadr[self.a.ids[s]]

    def joint(self, r, q):
        if len(r.target) != 7:
            raise Reject("expected 7 joints")
        out = q.copy()
        out[self.ix(r.side)] = r.target
        return out

    def finger(self, r, q):
        if len(r.target) != 20:
            raise Reject("expected 20 finger positions")
        ids = [
            self.m.jnt_qposadr[j]
            for j in self.m.actuator_trnid[:, 0]
            if self.m.joint(j).name.startswith(r.side + "_") and j not in self.a.arm
        ]
        out = q.copy()
        out[ids] = r.target
        return out

    def pose(self, r, q):
        if len(r.target) != 7:
            raise Reject("expected xyz,qw,qx,qy,qz")
        p, quat = np.asarray(r.target[:3], float), np.asarray(r.target[3:], float)
        if abs(np.linalg.norm(quat) - 1) > 0.0001:
            raise Reject("invalid orientation")
        self.a.fk(q)
        out = self.a.solve(r.side, (p, quat), q)
        if out is None:
            raise Reject("IK infeasible")
        return out

    def wrist(self, r, q):
        if len(r.target) != 1:
            raise Reject("expected local roll radians")
        self.a.fk(q)
        p, quat = self.a.pose(r.side)
        t = r.target[0] / 2
        rot = np.empty(4)
        mj.mju_mulQuat(rot, quat, np.array([math.cos(t), math.sin(t), 0.0, 0.0]))
        return self.pose(replace(r, target=tuple(p) + tuple(rot)), q)

    def plan(self, r, start):
        key = (r.skill, r.side, tuple(r.target), start.tobytes(), self.revision)
        if key in self.cache:
            self.cache.move_to_end(key)
            self.hits += 1
            return self.cache[key]
        end = self.skills[r.skill](r, start)
        if self.a.check([end]):
            raise Reject("invalid endpoint")
        path = smooth(start, end, self.dt)
        if self.a.check(self.a.path(start, end)):
            rng = np.random.default_rng(201)
            for _ in range(120):
                mid = (start + end) / 2
                mid[self.ix(r.side)] += rng.uniform(-0.75, 0.75, 7)
                if (
                    self.a.check([mid])
                    or self.a.check(self.a.path(start, mid))
                    or self.a.check(self.a.path(mid, end))
                ):
                    continue
                path = np.vstack(
                    [smooth(start, mid, self.dt), smooth(mid, end, self.dt)]
                )
                self.events.append(["detour", r.id])
                break
            else:
                raise Reject("no detour")
        path.flags.writeable = False
        self.cache[key] = path
        if len(self.cache) > 32:
            self.cache.popitem(last=False)
        return path

    def step(self, d, q):
        d.ctrl[:] = q[self.idx] + d.qfrc_bias[self.dof] / self.m.actuator_gainprm[:, 0]
        mj.mj_step(self.m, d)
        if self.a.contacts(d) or d.warning.number.any():
            raise Reject("contact or unstable")

    def preview(self, path):
        d = copy.copy(self.d)
        for q in path:
            self.step(d, q)
        if np.max(abs(d.qpos - path[-1])) > 0.03:
            raise Reject("predicted tracking error")

    def playback(self, path, overlap=True, delay=0, pace=False):
        t0 = clock()
        n = 0
        wake = []
        for chunk in stream(path, lambda: self.revision, overlap=overlap, delay=delay):
            for q in chunk:
                if pace:
                    due = t0 + n * self.dt
                    if due > clock():
                        sleep(max(0, due - clock()))
                    wake.append((clock() - due) * 1e3)
                t = clock()
                self.step(self.d, q)
                self.timings.append((clock() - t) * 1e6)
                self.command = q.copy()
                n += 1
        return wake

    def observe_and_replan(self, r, observe, threshold=0.003):
        obs = observe()
        if obs is None:
            raise Reject("lost target")
        point, stamp = obs
        if not np.isfinite(point).all() or not 0 <= self.d.time - stamp <= 0.1:
            raise Reject("invalid observation")
        delta = np.linalg.norm(np.subtract(point, r.target[:3]))
        if delta > threshold:
            self.invalidate()
            return replace(r, target=tuple(point) + tuple(r.target[3:]))
        return r

    def compose(self, paths):
        length = max(map(len, paths))
        result = np.broadcast_to(self.command, (length, len(self.command))).copy()
        for p in paths:
            result[: len(p)] += p - self.command
            result[len(p) :] += p[-1] - self.command
        return np.vstack([result, np.tile(result[-1], (250, 1))])

    def tracking_error(self):
        return np.max(abs(self.d.qpos - self.command))

    def run(self, requests, parallel=True):
        self.events = []
        status = {}
        start = self.d.time
        queue = self.expand(requests)
        ids = {r.id for r in queue}
        if len(ids) != len(queue):
            raise Reject("duplicate ID")
        for r in queue:
            if (
                r.side not in ("l", "r")
                or r.skill not in self.skills
                or not set(r.deps) <= ids
                or not np.isfinite(r.target).all()
            ):
                raise Reject("bad request")
        remaining = {r.id: set(r.deps) for r in queue}
        while remaining:
            ready = {k for k, v in remaining.items() if not v}
            if not ready:
                raise Reject("cycle")
            remaining = {k: v - ready for k, v in remaining.items() if k not in ready}
        while queue:
            ready = sorted(
                [r for r in queue if set(r.deps) <= status.keys()],
                key=lambda r: (-r.priority, r.deadline),
            )
            group = []
            taken = set()
            paths = []
            for r in ready:
                if any(status[k] != "done" for k in r.deps):
                    status[r.id] = "blocked"
                    queue.remove(r)
                    continue
                demand = set(r.resources) | {
                    r.side + (":hand" if r.skill == "finger" else ":arm")
                }
                if demand & taken:
                    continue
                try:
                    traj = self.plan(r, self.command)
                    if self.d.time - start + (len(traj) + 250) * self.dt > r.deadline:
                        raise Reject("deadline")
                except Reject as e:
                    if group:
                        continue
                    status[r.id] = str(e)
                    queue.remove(r)
                    continue
                if group and self.d.time - start + (
                    max(map(len, paths + [traj])) + 250
                ) * self.dt > min(x.deadline for x in group + [r]):
                    continue
                paths.append(traj)
                taken |= demand
                group.append(r)
                if not parallel:
                    break
            if not group:
                continue
            while group:
                batch = self.compose(paths)
                try:
                    self.preview(batch)
                    break
                except Reject as e:
                    if len(group) > 1:
                        self.events.append(["serialize", group.pop().id, str(e)])
                        paths.pop()
                    else:
                        status[group[0].id] = str(e)
                        queue.remove(group.pop())
            if not group:
                continue
            self.playback(batch)
            if self.tracking_error() > 0.03:
                raise Reject("tracking error")
            self.events.append(["execute", [r.id for r in group], len(batch)])
            for r in group:
                status[r.id] = "done"
                queue.remove(r)
        return dict(status=status, events=self.events, sim=self.d.time - start)

    def revise(self, r, fraction, feedback):
        # Pause on a velocity-continuous time warp, validate a new target from feedback.
        p = self.plan(r, self.command)
        n = int(len(p) * fraction)
        span = min(240, len(p) - n - 1)
        if n < 2 or span < 40:
            raise Reject("insufficient braking horizon")
        u = np.arange(1, span + 1) / span
        ix = n - 1 + span * (u - u**3 + 0.5 * u**4)
        k = ix.astype(int)
        brake = p[k] + (ix - k)[:, None] * (p[k + 1] - p[k])
        stopped = np.vstack([p[:n], brake, np.tile(brake[-1], (180, 1))])
        self.preview(stopped)
        self.playback(stopped)
        self.invalidate()
        self.a.fk(self.d.qpos)
        obs = self.a.pose(r.side)
        new = feedback(obs)
        result = self.run([replace(new, deps=())])
        result.update(brake_ms=span * self.dt * 1000, hold_ms=180 * self.dt * 1000)
        return result
