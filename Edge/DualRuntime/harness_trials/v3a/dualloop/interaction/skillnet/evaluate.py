"""Orin / PC paired trials. Fresh RGB after every physical step, no oracle inputs."""

import csv, time
from .episodes import *
from .chunk import Chunk, Recall, torch
from ...tiers import Pool, Epoch
from hashlib import sha256


def execute(s, model, method, nets, stats):
    if method == "A0":
        return model.simulate_pull(s)["status"]
    out = probe(s, model)
    if isinstance(out, str):
        return out
    pts, cmd = out
    net, mem = nets
    k = None
    if method in ("A1", "A3", "A4"):
        t = time.perf_counter_ns()
        k = mem.rank(pts)[0]
        stats["retrieval_us"] = (time.perf_counter_ns() - t) / 1000
    for step in [2, 4, 6]:
        if method in ("A1", "nearest"):
            prior = k if k is not None else np.clip(round(analytic(pts[:3])), -8, 8)
            path = arc(prior, plane(pts))[step : step + 2]
        else:
            t = time.perf_counter_ns()
            try:
                path = net.predict(pts, k)
            except ValueError:
                return "rejected"
            stats["network_us"] += (time.perf_counter_ns() - t) / 1000
            stats["chunks"] += 1
        for d in path:
            end = cmd[-1] + D * d
            if s.drive(np.linspace(cmd[-1], end, 73)) > 0.033:
                return "tracking"
            cmd.append(end)
            if len(cmd) < 9 and not observe(s, end, pts):
                return "vision"
    return score(s, 0)


def load(root):
    mem = Recall(root / "memory.pt")
    actor = Chunk()
    actor.load_state_dict(
        torch.load(root / "chunk.pt", weights_only=True, map_location="cpu")
    )
    return actor.eval(), mem


def run(root, n, first, name, match=False, ablate=False):
    from .matched import matched

    def init():
        pair = load(root)
        if not match:
            return pair
        updated = Chunk()
        updated.load_state_dict(
            torch.load(root / "updated.pt", map_location="cpu", weights_only=True)
        )
        return (*pair, updated.eval())

    torch.set_num_threads(1)
    model = Interaction3D(fast_rgb=True)
    paths = ["A0", "nearest", "A1", "A2", "A3"]
    if match:
        paths = ["A0", "G", "B1", "B2", "B3", "B4", "guard"]
    if ablate:
        if not match:
            raise ValueError("ablation requires matched controller")
        paths = ["A0", "B4no", "B4"]
    files = ["memory.pt", "chunk.pt"] + (["updated.pt"] if match else [])
    pool = Pool(2**20)
    key = tuple(sha256((root / p).read_bytes()).hexdigest() for p in files)
    size = sum((root / p).stat().st_size for p in files)
    s = Scene()
    try:
        epoch = Epoch("warm", "initial", "pull", 0, 0, ())
        pool.bind(epoch)
        with pool.lease(epoch, key, size, init) as warm:
            actor, mem = warm[:2]
            pts = np.array([[0, 0, 0], [0, -D, 0], [0, -2 * D, 0]])
            actor.predict(pts, mem.rank(pts)[0])
        setup(s, 111, "plain")
        model.simulate_pull(s)
        with (root / name).open("x", newline="") as f:
            w = None
            for i in range(n):
                seed = first + i
                case = ["plain", "size", "tilt", "stress", "tiny"][(i // 3) % 5]
                order = paths[i % len(paths) :] + paths[: i % len(paths)]
                if (i // len(paths)) % 2:
                    order = order[::-1]
                for method in order:
                    setup(s, seed, case)
                    epoch = Epoch(str(seed), method, "pull", 0, 0, ())
                    pool.bind(epoch)
                    row = dict(
                        seed=seed,
                        case=case,
                        mode=method,
                        retrieval_us=0,
                        network_us=0,
                        chunks=0,
                        fallback=0,
                    )
                    start = time.perf_counter_ns()
                    with pool.lease(epoch, key, size, init) as nets:
                        status = (matched if match else execute)(
                            s, model, method, nets, row
                        )
                    row.update(status=status, ms=(time.perf_counter_ns() - start) / 1e6)
                    if w is None:
                        w = csv.DictWriter(f, fieldnames=list(row))
                        w.writeheader()
                    w.writerow(row)
                f.flush()
                if i % 15 == 0:
                    print(i, flush=True)
    finally:
        pool.close()
        s.r.close()


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]),
        sys.argv[4],
        "--match" in sys.argv,
        "--ablate" in sys.argv,
    )
