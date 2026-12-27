"""Replay archived Qwen DAG plans, only hand ownership is symbolic."""

from .evaluate import *
from .matched import matched


def cycle(plan, act):
    held = {}
    done = []
    for word in plan.split():
        hand, v, obj = word[:2], word[2:4], word[4:]
        if hand not in ("左手", "右手") or obj not in ("外柄", "内柄"):
            return "invalid", done
        if v == "松开" and held.get(hand) == obj and obj in done:
            del held[hand]
        elif (
            v == "抓握"
            and hand not in held
            and obj not in held.values()
            and obj not in done
        ):
            if obj == "内柄" and "外柄" not in done:
                return "dependency", done
            held[hand] = obj
        elif v in ("直拉", "弧拉") and held.get(hand) == obj and obj not in done:
            status = act(len(done), v)
            if status != "ok":
                return status, done
            done.append(obj)
        else:
            return "invalid", done
    return ("ok" if len(done) == 2 else "incomplete"), done


def replay_plans(root):
    plans = {}
    for line in (
        (Path(__file__).parents[1] / "complex/sim2.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
    ):
        r = json.loads(line)
        if r["tag"] == "dag":
            plans[r["i"]] = r["plan"]
    torch.set_num_threads(1)
    nets = (*load(root), Chunk())
    nets[-1].load_state_dict(
        torch.load(root / "updated.pt", map_location="cpu", weights_only=True)
    )
    nets[-1].eval()
    s = Scene()
    model = Interaction3D(fast_rgb=True)
    try:
        with (root / "chains.csv").open("x", newline="") as f:
            w = csv.writer(f)
            w.writerow(["task", "rep", "mode", "status", "completed", "attempts", "ms"])
            for i, plan in sorted(plans.items()):
                for rep in range(10):
                    for m in ["A0", "B3", "B4", "guard"]:
                        calls = []

                        def act(j, v):
                            hinge = ({20: 9, 21: 10}.get(i, i) + j) % 2 == 0
                            if (v == "弧拉") != hinge:
                                return "intent"
                            seed = (
                                300000
                                + 300 * i
                                + 6 * rep
                                + 3 * j
                                + (1 + rep % 2 if hinge else 0)
                            )
                            calls.append(seed)
                            setup(
                                s,
                                seed,
                                ["plain", "size", "tiny", "tilt", "stress"][rep % 5],
                            )
                            return matched(s, model, m, nets, dict(network_us=0))

                        start = time.perf_counter()
                        status, done = cycle(plan, act)
                        w.writerow(
                            [
                                i,
                                rep,
                                m,
                                status,
                                len(done),
                                len(calls),
                                (time.perf_counter() - start) * 1000,
                            ]
                        )
                    f.flush()
    finally:
        s.r.close()


if __name__ == "__main__":
    replay_plans(Path(sys.argv[1]))
