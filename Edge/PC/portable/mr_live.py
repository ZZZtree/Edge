from whole_v2 import *
from motion.carry import Integrated as Bench
from brain.frozen import Memory
import paramiko, os


def ask(st):
    t = time.monotonic()
    inp.write(json.dumps(st) + "\n")
    inp.flush()
    for line in output:
        if line.startswith("RESULT="):
            k = line.strip().split("=")[1]
            assert k in ["A", "B", "R"]
            return k, round((time.monotonic() - t) * 1000)
    raise RuntimeError("backend disconnected")


def train():
    data = list(
        map(
            json.loads,
            (root / "results/whole.jsonl").read_text(encoding="utf8").splitlines(),
        )
    )
    # Fit from g=1, gate on g=2. Missing alternate outcomes never counted as wins.
    priors = {
        r["name"]: r["trace"][-1]["k"] for r in data if r["ok"] and r["pose"][0] == 1
    }
    correct = wrong = 0
    for r in data:
        if r["pose"][0] == 2 and r["ok"] and r["name"] in priors:
            if priors[r["name"]] == r["trace"][-1]["k"]:
                correct += 1
            else:
                wrong += 1
    cfg = dict(
        priors=priors,
        agree=correct,
        disagree=wrong,
        enabled=correct >= 3 and wrong == 0,
    )
    (root / "results/mr_policy.json").write_text(
        json.dumps(cfg, ensure_ascii=False), encoding="utf8"
    )
    return cfg


def episode(b, r):
    idx = r["idx"]
    rng = np.random.default_rng(85000 + idx)
    r = dict(
        r,
        pose=[
            *r["pose"][:2],
            int(rng.integers(-50, 51)),
            *rng.integers(-20, 21, 2).tolist(),
        ],
    )
    b.reset(r)
    trace = []
    last = None
    res = None
    dag = {"observe": []}
    done = []
    hist = "success:" + r["name"] + str(r["pose"][1])
    rank = cfg["priors"].get(r["name"], "B") if cfg["enabled"] and r["pose"][1] else "B"
    while len(done) < len(dag):
        n = next(k for k, v in dag.items() if k not in done and set(v) <= set(done))
        done.append(n)
        rev = len(trace)
        if n.startswith("observe"):
            if rev:
                for _ in range(20):
                    b.step(b.d, b.start, np.zeros(20))
            obs = b.observe(b.d)
            if obs is None:
                break
            mem.observe(r["name"], idx, obs["xyz"])
            dag["plan" + str(rev)] = [n]
        elif n.startswith("plan"):
            st = dict(
                idx=idx,
                item=r["name"],
                obs=obs,
                pose="直立" if r["pose"][1] else "横放",
                joint_rad=b.d.qpos[27:54].round(2).tolist(),
                wrist=b.d.body("r_arm_link7").xpos.round(4).tolist(),
                history=mem.get(hist),
                failure=last,
                rank=rank,
            )
            raw, ms = ask(st)
            k = rank if raw == "R" else raw
            if rev and k == trace[0]["k"]:
                k = "B" if k == "A" else "A"
            dag["preview" + str(rev)] = [n]
        elif n.startswith("preview"):
            t = time.monotonic()
            pre = b.run(k, obs, True, extended=True)
            trace.append(
                dict(
                    raw=raw,
                    k=k,
                    ms=ms,
                    preview=pre,
                    pre_ms=round((time.monotonic() - t) * 1000),
                )
            )
            if pre["ok"]:
                dag["execute"] = [n]
            elif not rev:
                last = [k, pre["why"]]
                mem.put("failure:" + str(idx), last)
                dag["observe1"] = [n]
        elif n == "execute":
            res = b.run(k, obs, False, extended=True)
            dag["verify"] = [n]
        elif n == "verify":
            if res["ok"]:
                mem.put(hist, k)
    ok = bool(res and res["ok"])
    mem.put("episode:" + str(idx), [k if trace else None, ok])
    return dict(
        idx=idx,
        name=r["name"],
        pose=r["pose"],
        origin=b.origin.tolist(),
        obs=obs,
        trace=trace,
        result=res,
        ok=ok,
        dag=dag,
        done=done,
    )


if __name__ == "__main__":
    cfg = train()
    c = paramiko.SSHClient()
    c.load_system_host_keys()
    c.connect(
        os.environ["ROCK_HOST"], username="rock", password=os.environ["ROCK_PASSWORD"]
    )
    ch = c.get_transport().open_session()
    ch.set_combine_stderr(True)
    ch.settimeout(100)
    ch.exec_command("bash ~/portable/watch.sh mr_agent")
    inp = ch.makefile_stdin("w")
    output = ch.makefile("r")
    mem = Memory(root / "results/mr_live.db")
    path = root / "results/mr_live.jsonl"
    done = (
        {
            r["idx"]
            for r in map(json.loads, path.read_text(encoding="utf8").splitlines())
        }
        if path.exists()
        else set()
    )
    try:
        with path.open("a", encoding="utf8") as f:
            for i in sizes:
                b = Bench(i)
                try:
                    for r in rows:
                        if r["idx"] // 6 != i or r["idx"] in done:
                            continue
                        z = episode(b, r)
                        print(json.dumps(z, ensure_ascii=False), file=f, flush=True)
                        print(z["idx"], z["ok"], flush=True)
                finally:
                    b.close()
    finally:
        ch.shutdown_write()
        ch.recv_exit_status()
        c.close()
