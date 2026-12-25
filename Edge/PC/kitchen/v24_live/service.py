import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v23"))
from stack import *
from broker import Broker, listen


def execute(root, commands, proc=None, pool=None, view=None):
    r = Kitchen(START)
    for _ in range(80):
        r.drive()
    if proc:
        pool.submit(view.capture, r.d.qpos.copy()).result()
    b = Broker(root, sense(r), int(os.getenv("AHEAD", "3")))
    server = listen(b)
    print("READY", flush=True)
    try:
        n = 0
        while True:
            job = b.take(lambda: sense(r))
            if not job:
                return True
            act = Place(r, job["base"], job["job"])
            tr = f"{n}-G"
            n += 1
            cmd = job["text"]

            def instructions():
                left = act.src < 2
                go_left = act.dst < act.src
                expected = ("A" if left else "B") + ("A" if go_left else "B") + "A"
                prompts = [
                    f"从{'左' if left else '右'}侧取物。",
                    f"下一步向{'左' if go_left else '右'}侧移动。",
                    "到达目标位置后放下物品并松开。",
                ]
                return expected, prompts, cmd

            if proc:
                expected, prompts, _ = instructions()
                res, _ = stream(
                    root,
                    tr,
                    "G",
                    r,
                    act,
                    proc,
                    pool,
                    view,
                    lambda *x: None,
                    lambda: False,
                    cmd,
                    expected,
                    prompts,
                )
            else:
                for _ in range(2400):
                    act.tick()
                res = act.result()
            res.update(task=job, trial=tr)
            with (root / "steps.jsonl").open("a") as f:
                print(json.dumps(res), file=f)
            b.commit(sense(r), res["ok"], res.get("control_p99"))
            print(tr, res["ok"], flush=True)
    finally:
        server.shutdown()
        server.server_close()
        (root / "control.sock").unlink(missing_ok=True)
        b.close()


def run(root):
    root.mkdir()
    commands = []
    if os.getenv("DRY"):
        return execute(root, commands)
    os.environ["ACTION_HEAD"] = "1"
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d, ThreadPoolExecutor(
        max_workers=1
    ) as pool:
        path = Path(d) / "frames"
        ring = np.memmap(path, mode="w+", dtype=np.uint8, shape=(16, 540, 800, 3))
        proc = Process(root, path)
        try:
            proc.send("map")
            if proc.recv() != "mapped 8":
                raise RuntimeError("mapping failed")
            proc.depth = 8
            view = pool.submit(Scene, proc, ring, START, Kitchen).result()
            try:
                ok = execute(root, commands, proc, pool, view)
            finally:
                pool.submit(view.cam.close).result()
            proc.close()
            return ok
        finally:
            if proc.p.poll() is None:
                proc.p.terminate()
                proc.p.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(0 if run(Path(sys.argv[1])) else 3)
