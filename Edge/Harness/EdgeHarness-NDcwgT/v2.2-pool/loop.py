"""One-block dual-arm inspection with real IK and versioned goal changes."""

import argparse, json, multiprocessing, time, hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from adaptive import CASES, Lift, TableRobot, solve_path, np
from camera import Camera
from bandwidth import marker

clock = time.monotonic


def ms(t):
    return round(1000 * t, 4)


# The five edges are sequential. Joint targets can be prepared as soon as
# their calibrated origin and destination are known.
STARTS = (1100, 1196, 1292, 1388, 1484)
SPAN = 96
GOALS = (28, 0, -28, 0, 28)
CHANGE = 1460


def init_worker():
    global solver
    solver = TableRobot()


def prepare(key):
    origin, height, cap, offset = key
    t = clock()
    cpu = time.process_time()
    y = origin + offset / 1000
    path = solve_path(solver, y, height / 1000)
    extra = solve_path(solver, y, (height + cap) / 1000) - path
    if not np.isfinite(path).all() or not np.isfinite(extra).all():
        raise ValueError("invalid IK result")
    return key, (path, extra), t, clock(), ms(time.process_time() - cpu)


def digest(pair):
    h = hashlib.sha256()
    for x in pair:
        h.update(x.tobytes())
    return h.hexdigest()[:16]


class Loop(Lift):
    def __init__(self, r, cam, worker, mode, change, t0, height=50):
        init_cpu = time.process_time()
        super().__init__(r, cam, dict(action="cycle", height_mm=height, hold_ms=3000))
        self.marker_fn = marker
        self.initial_cpu = ms(time.process_time() - init_cpu)
        self.worker = worker
        self.mode = mode
        self.t0 = t0
        self.change = change
        self.ahead = mode in "CD"
        self.memo = mode in "BD"
        self.version = 0
        self.goals = list(GOALS)
        self.retired = []
        self.jobs = []
        self.trace = []
        self.reused = 0
        self.stale = 0
        self.pending = {}
        self.cache = {}
        self.live = {}
        self.peak_bytes = 0
        self.current = self.add((r.path, self.extra))
        if self.memo:
            self.cache[self.key(0)] = self.current
        self.segment = 0
        self.moving = False
        self.offset = 0
        self.x = 0.0
        self.origin = None
        self.waits = []
        self.wait_start = None
        self.wait_steps = 0
        self.yerr = []
        self.used = []
        self.gated = []
        if mode == "B":
            for j in range(len(GOALS)):
                self.schedule(j)
                self.get(j, True)

    def key(self, offset):
        return (self.shift, self.h, self.cap, offset)

    def add(self, pair):
        self.live[id(pair)] = pair
        self.peak_bytes = max(
            self.peak_bytes, sum(a.nbytes + b.nbytes for a, b in self.live.values())
        )
        return pair

    def log(self, op, j, **extra):
        self.trace.append(
            dict(t_ms=ms(clock() - self.t0), tick=self.i, op=op, edge=j, **extra)
        )

    def schedule(self, j):
        if j in self.pending or j >= len(self.goals):
            return
        goal = self.goals[j]
        key = self.key(goal)
        record = dict(key=key, version=self.version if j == 4 else 0, edge=j)
        self.pending[j] = record
        if key in self.cache:
            record["pair"] = self.cache[key]
            self.reused += 1
            self.log("hit", j, goal=goal)
        else:
            task = dict(
                edge=j,
                goal=goal,
                version=record["version"],
                submit_ms=ms(clock() - self.t0),
                invalid=False,
            )
            self.jobs.append(task)
            record.update(future=self.worker.submit(prepare, key), task=task)
            self.log("submit", j, goal=goal)

    def get(self, j, block=False):
        record = self.pending[j]
        if "pair" not in record:
            f = record["future"]
            if not block and not f.done():
                return None
            key, pair, start, end, cpu = f.result(timeout=5)
            task = record["task"]
            task.update(
                start_ms=ms(start - self.t0), end_ms=ms(end - self.t0), cpu_ms=cpu
            )
            if key != record["key"]:
                raise RuntimeError("wrong result")
            record["pair"] = self.add(pair)
            del record["future"]
            if self.memo:
                self.cache[key] = pair
        return record["pair"]

    def collect(self):
        for j in list(self.pending):
            self.get(j)
        # Drop obsolete cached poses when the remaining route no longer uses them.
        remaining = self.goals[self.segment :]
        self.cache = {k: p for k, p in self.cache.items() if k[-1] in remaining}
        keep = {id(self.current)} | {id(p) for p in self.cache.values()}
        keep.update(id(d["pair"]) for d in self.pending.values() if "pair" in d)
        self.live = {i: p for i, p in self.live.items() if i in keep}

    def revise(self, new_goal):
        self.version += 1
        self.goals[-1] = new_goal
        self.log("target_changed", 4, goal=new_goal)
        old = self.pending.pop(4, None)
        if old is not None:
            self.stale += 1
            self.log("invalidate", 4, goal=old["key"][-1])
            if "task" in old:
                old["task"]["invalid"] = True
            if "future" in old:
                self.retired.append(old)
            self.collect()
            self.schedule(4)

    def feedback(self, image):
        if self.origin is not None:
            self.ref = self.origin - 0.30 * self.x
        super().feedback(image)
        if self.origin is None and self.ref is not None:
            self.origin = self.ref + 0.30 * self.x

    def check_hold(self):
        self.yerr.append(
            abs(
                1000 * self.r.d.body("payload").xpos[1]
                - CASES[self.r.scene_id][1]
                - self.x
            )
        )

    def tick(self):
        self.collect()
        if self.i == 700 and self.ahead:
            self.schedule(0)
        if self.i == CHANGE and self.change and not self.version:
            self.revise(-16)
        j = self.segment
        if j < len(STARTS) and self.i >= STARTS[j]:
            if not self.moving:
                if self.wait_start is None:
                    self.wait_start = clock()
                    self.schedule(j)
                target = self.get(j)
                if target is None:
                    # Keep running the physics and checking contact at 200 Hz while waiting.
                    if clock() - self.wait_start > 5:
                        raise TimeoutError("planner unavailable")
                    self.r.step(5)
                    self.hold.append(self.r.height() * 1000)
                    self.bilateral &= min(self.r.forces().values()) > 0.05
                    self.check_hold()
                    self.wait_steps += 1
                    return False
                rec = self.pending[j]
                if rec["key"] != self.key(self.goals[j]) or (
                    j == 4 and rec["version"] != self.version
                ):
                    raise RuntimeError("stale target at execution gate")
                self.waits.append(ms(clock() - self.wait_start))
                self.wait_start = None
                self.moving = True
                self.log("move", j, goal=self.goals[j], version=rec["version"])
                self.used.append((self.goals[j], digest(target)))
                if self.ahead:
                    self.schedule(j + 1)
            u = (self.i + 1 - STARTS[j]) / SPAN
            u = u * u * (3 - 2 * u)
            self.x = self.offset + u * (self.goals[j] - self.offset)
            path, extra = self.pending[j]["pair"]
            self.r.path = self.current[0] + u * (path - self.current[0])
            self.extra = self.current[1] + u * (extra - self.current[1])
        done = super().tick()
        if 1000 <= self.i <= 1600:
            self.check_hold()
        if self.moving and self.i == STARTS[j] + SPAN:
            self.current = self.pending.pop(j)["pair"]
            self.offset = self.goals[j]
            self.log("arrive", j, goal=self.offset)
            self.gated.append(round(self.yerr[-1], 3))
            self.segment += 1
            self.moving = False
        return done

    def drain(self):
        for old in self.retired:
            _, _, start, end, cpu = old["future"].result(timeout=5)
            old["task"].update(
                start_ms=ms(start - self.t0), end_ms=ms(end - self.t0), cpu_ms=cpu
            )
        self.retired.clear()

    def score(self):
        d = super().result()
        target = CASES[self.r.scene_id][1] + self.goals[-1]
        landing = float(
            np.linalg.norm(self.r.d.body("payload").xpos[:2] * 1000 - [594, target])
        )
        z = abs(self.r.height() * 1000)
        ok = (
            self.bilateral
            and self.segment == 5
            and max(self.gated) < 10
            and max(self.yerr) < 20
            and max(abs(np.array(self.hold) - self.h)) <= 15
            and landing < 25
            and z < 5
            and not self.r.contacts()
        )
        return dict(
            success=bool(ok),
            bilateral=bool(self.bilateral),
            released=not self.r.contacts(),
            landing_mm=round(landing, 3),
            actual_y_mm=round(float(1000 * self.r.d.body("payload").xpos[1]), 3),
            final_z_mm=round(z, 3),
            target_mm=target,
            tracking_mm=round(max(self.yerr), 3),
            gate_errors=self.gated,
            height_error_mm=d["hold_max_error_mm"],
            feedback=d["feedback_frames"],
        )


def run(r, cam, worker, mode, change, pace=True):
    times = []
    start_cpu = time.process_time()
    t = clock()
    loop = Loop(r, cam, worker, mode, change, t)
    begin = clock()
    steps = 0
    while True:
        if pace:
            remaining = begin + steps * 0.005 - clock()
            if remaining > 0:
                time.sleep(remaining)
        times.append(clock())
        done = loop.tick()
        steps += 1
        if done:
            break
        if 1000 <= loop.i <= 1600 and steps % 8 == 0:
            loop.feedback(cam.render())
    if pace:
        remaining = begin + steps * 0.005 - clock()
        if remaining > 0:
            time.sleep(remaining)
    finish = clock()
    loop.drain()
    result = loop.score()
    gap = np.diff(times) * 1000
    result.update(
        mode=mode,
        change=change,
        steps=steps,
        start_mono=t,
        end_mono=finish,
        elapsed_ms=ms(finish - t),
        start_ms=ms(begin - t),
        motion_ms=ms(finish - begin),
        wait_ms=round(sum(loop.waits), 3),
        wait_steps=loop.wait_steps,
        gaps=np.round(gap, 5).tolist(),
        p99_ms=round(float(np.percentile(gap, 99)), 3),
        over10=int(sum(gap > 10)),
        max_ms=round(float(max(gap)), 3),
        calls=1 + len(loop.jobs),
        hits=loop.reused,
        invalidated=loop.stale,
        peak_bytes=loop.peak_bytes,
        main_cpu_ms=ms(time.process_time() - start_cpu),
        initial_cpu_ms=loop.initial_cpu,
        plan_cpu_ms=round(sum(j["cpu_ms"] for j in loop.jobs), 3),
        jobs=loop.jobs,
        trace=loop.trace,
        used=loop.used,
        waits=loop.waits,
    )
    print(
        mode,
        change,
        {
            k: result[k]
            for k in [
                "success",
                "landing_mm",
                "height_error_mm",
                "tracking_mm",
                "elapsed_ms",
                "wait_ms",
                "calls",
                "hits",
                "invalidated",
                "p99_ms",
            ]
        },
        flush=True,
    )
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    with ProcessPoolExecutor(
        max_workers=1,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=init_worker,
    ) as worker:
        worker.submit(prepare, (0, 50, 36, 0)).result(timeout=30)
        r = TableRobot()
        cam = Camera(r)
        try:
            cam.render()
            for rep in range(args.rounds):
                for change in (False, True):
                    order = ("ABDC", "CDBA", "BCAD", "DACB")[rep % 4]
                    for mode in order[::-1] if change else order:
                        data = run(r, cam, worker, mode, change, not args.quick)
                        data.update(rep=rep, quick=args.quick)
                        (args.out / f"{rep}-{int(change)}-{mode}.json").write_text(
                            json.dumps(data)
                        )
        finally:
            cam.close()


if __name__ == "__main__":
    main()
