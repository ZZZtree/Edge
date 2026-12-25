"""Timed multimodel simulation. No physical robot transport."""

import argparse, subprocess, tempfile, threading, queue, os
from concurrent.futures import ThreadPoolExecutor
from adaptive import mj, CASES as SCENES
from transfer import CASES, schedule
from loop import (
    Loop,
    TableRobot,
    Camera,
    init_worker,
    prepare,
    np,
    clock,
    time,
    multiprocessing,
    ProcessPoolExecutor,
    Path,
    json,
)


class CameraWorker:
    def __init__(self, proc, ring):
        self.proc = proc
        self.ring = ring
        self.robot = TableRobot()
        self.cam = Camera(self.robot)
        self.cam.render()

    def capture(self, seq, due, t, qpos):
        self.robot.d.qpos[:] = qpos
        mj.mj_forward(self.robot.m, self.robot.d)
        if self.proc.depth and seq >= self.proc.depth:
            ack = self.proc.acks.get(timeout=3)
            if ack != seq - self.proc.depth:
                raise RuntimeError("camera slot retirement order")
        image = self.cam.render(
            out=self.ring[2 * (seq % self.proc.depth) if self.proc.depth else seq % 64]
        )
        self.proc.send(f"frame {seq} {due} {t} {clock()}")
        return image


class Process:
    def __init__(self, root, ring):
        env = os.environ.copy()
        if env.get("ACTION_HEAD") == "1":
            env["LD_LIBRARY_PATH"] = (
                str(Path("runs/action_head").resolve())
                + ":"
                + env.get("LD_LIBRARY_PATH", "")
            )
        self.p = subprocess.Popen(
            [
                "runs/multi" if os.environ["BASE"]=="1" else "perf/split_worker" if os.getenv("SPLIT64") else ("perf/cache_worker" if os.getenv("KEEP_PREFIX") else "bench_equal/worker"),
                os.path.expanduser("~/models/qwen3.5-9b-q4_k_m.gguf"),
                str(ring),
                str(root),
            ],
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.lock = threading.Lock()
        self.lines = queue.Queue()
        self.acks = queue.Queue()
        self.depth = 0
        threading.Thread(target=self.read, daemon=True).start()
        while self.recv() != "READY":
            pass

    def send(self, cmd):
        with self.lock:
            print(cmd, file=self.p.stdin, flush=True)

    def read(self):
        for line in self.p.stdout:
            if line.startswith("ack "):
                self.acks.put(int(line.split()[1]))
            else:
                self.lines.put(line.strip())
        self.lines.put(None)

    def recv(self):
        msg = self.lines.get(timeout=90)
        if msg is None:
            raise RuntimeError("model worker stopped")
        return msg

    def close(self):
        self.p.stdin.close()
        if self.p.wait(timeout=25):
            raise RuntimeError("model exit")


def run(root, trial, r, cam, ik, proc, pool, async_cam, sync_cam, case):
    mode = trial[-1]
    proc.send(f"begin {trial} {mode}")
    if case.name != "base":
        for i, text in enumerate(case.prompts):
            proc.send(f"prompt {i} {text}")
    r.scene_id = case.scene
    begin = clock()
    loop = Loop(r, cam, ik, "D", False, begin, case.height)
    loop.goals[-1] = case.target(case.planned)
    scheduled_gap = mode in "KLTWXFG"
    camera_steps = schedule(case.cadence if scheduled_gap else "steady")
    seqs = {step: i for i, step in enumerate(camera_steps)}
    start = clock()
    if scheduled_gap and mode != "X":
        proc.send(
            f"calendar {start} "
            + " ".join(str((step - 1) * 5) for step in camera_steps)
        )
    times = []
    decisions = []
    pending = None
    stalls = []
    for step in range(1, 2401):
        due = start + (step - 1) * 0.005
        delta = due - clock()
        if delta > 0:
            time.sleep(delta)
        times.append(clock())
        if step == 17 and (mode in "EIJUPS" or scheduled_gap):
            proc.send("prime")
        if step in (321, 1025, 1681):
            proc.send(f"ask {(321,1025,1681).index(step)} {clock()}")
        if step in (701, 1461, 1901):
            arrival = clock()
            cmd, i, choice = proc.recv().split()
            assert cmd == "choice" and int(i) == len(decisions)
            decisions.append(choice)
            stalls.append((clock() - arrival) * 1000)
            print(trial, step, choice, round(stalls[-1], 2), flush=True)
            if step == 701:
                loop.goals[:4] = case.waypoints(choice)
            elif step == 1461:
                if choice != case.planned:
                    loop.revise(case.target(choice))
            elif choice != "A":
                raise RuntimeError("Qwen requested hold, stopped before release")
        done = loop.tick()
        if loop.wait_steps:
            raise RuntimeError("IK missed its window")
        if step in seqs:
            if pending is not None:
                image = (
                    pending.result(timeout=2) if mode in "DEIJUPSKLTWXFG" else pending
                )
                if 1000 <= step - 8 < 1600:
                    current = loop.x
                    loop.x = offset
                    loop.feedback(image)
                    loop.x = current
            offset = loop.x
            args = (seqs[step], due, clock(), r.d.qpos.copy())
            pending = (
                pool.submit(async_cam.capture, *args)
                if mode in "DEIJUPSKLTWXFG"
                else sync_cam.capture(*args)
            )
    assert done
    if mode in "DEIJUPSKLTWXFG":
        pending.result(timeout=2)
    if clock() < start + 12:
        time.sleep(max(0, start + 12 - clock()))
    stop = clock()
    proc.send("end")
    end, leases = proc.recv().split()
    assert end == "end"
    for seq in range(300 - proc.depth, 300):
        if proc.acks.get(timeout=3) != seq:
            raise RuntimeError("incomplete camera drain")
    finish = clock()
    loop.drain()
    score = loop.score()
    gap = np.diff(times) * 1000
    score.update(
        scenario=case.name,
        prompts=case.prompts,
        expected=case.expected,
        origin_mm=SCENES[case.scene][1],
        observed_mm=loop.shift * 1000,
        height_mm=case.height,
        contact_mu=float(loop.min_friction),
        commanded_mu=SCENES[case.scene][2],
        cadence=case.cadence,
        trial=trial,
        mode=mode,
        choices="".join(decisions),
        gate_wait_ms=stalls,
        start=start,
        begin=begin,
        end=stop,
        finish=finish,
        leases=int(leases),
        gaps=np.round(gap, 5).tolist(),
        late_ms=np.round(
            (np.asarray(times) - start) * 1000 - np.arange(2400) * 5, 5
        ).tolist(),
        trace=loop.trace,
        used=loop.used,
        jobs=loop.jobs,
        invalidated=loop.stale,
        wait_ms=sum(loop.waits),
    )
    (root / (trial + ".json")).write_text(json.dumps(score))
    print(
        trial,
        score["success"],
        score["choices"],
        score["landing_mm"],
        score["feedback"],
        "gap",
        np.round(np.percentile(gap, [99, 100]), 2),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("order", nargs="+")
    parser.add_argument("--transfer", action="store_true")
    args = parser.parse_args()
    if any(
        not order
        or len(set(order)) != len(order)
        or set(order) - set("ABCDEIJUPSKLTWXFG")
        for order in args.order
    ):
        parser.error("Use a unique sequence from ABCDEIJUPSKLTWXFG per round")
    suite = any(c in "XFG" for c in "".join(args.order))
    if suite and set("".join(args.order)) - set("XFG"):
        parser.error("run XFG separately from legacy profiles")
    if args.transfer and (not suite or len(args.order) % (len(CASES) - 1)):
        parser.error("transfer requires one XFG order per scenario and round")
    root = args.root
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d, ProcessPoolExecutor(
        max_workers=1,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=init_worker,
    ) as worker, ThreadPoolExecutor(max_workers=1) as pool:
        worker.submit(prepare, (0, 50, 36, 0)).result(timeout=30)
        path = Path(d) / "frames"
        ring = np.memmap(path, mode="w+", dtype=np.uint8, shape=(64, 540, 800, 3))
        ring[:] = 0
        proc = Process(root, path)
        if suite:
            proc.send("map")
            tag, depth = proc.recv().split()
            if tag != "mapped" or int(depth) not in range(1, 33):
                raise RuntimeError("camera ring unavailable")
            proc.depth = int(depth)
        r = TableRobot()
        cam = Camera(r)
        cam.render()
        sync_cam = CameraWorker(proc, ring)
        async_cam = pool.submit(CameraWorker, proc, ring).result()
        try:
            for rep, order in enumerate(args.order):
                for mode in order:
                    run(
                        root,
                        f"{rep}-{mode}",
                        r,
                        cam,
                        worker,
                        proc,
                        pool,
                        async_cam,
                        sync_cam,
                        (
                            CASES[1 + rep % (len(CASES) - 1)]
                            if args.transfer
                            else CASES[0]
                        ),
                    )
        finally:
            pool.submit(async_cam.cam.close).result()
            sync_cam.cam.close()
            cam.close()
            proc.close()


if __name__ == "__main__":
    main()
