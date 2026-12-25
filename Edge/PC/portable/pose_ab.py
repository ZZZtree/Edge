from BrainDesk import Desk, DEFAULT, ITEMS
from angle_rsi import *
from concurrent.futures import ProcessPoolExecutor


def test(idx):
    layout = [p[:] for p in DEFAULT]
    layout[0], layout[idx] = layout[idx], layout[0]
    b = Desk(layout, idx)
    try:
        with open(f"results/pose{idx}.jsonl", "w") as f:
            for yaw in [-70, -45, -30, 0, 30, 45, 70, 90]:
                b.reset(dict(pose=[0, False, yaw, 15, 10]))
                for _ in range(60):
                    b.step(b.d, b.start, np.zeros(20))
                b.origin = b.d.xpos[b.obj].copy()
                o = detect(b.capture(b.d), b.seed, 0.255, True)
                if not o or not o["flat"]:
                    print(json.dumps([idx, yaw, o, {}]), file=f, flush=True)
                    continue
                y = o["yaw"]
                base = np.clip(y if abs(y) >= 7 else 0, -8, 19)
                variants = dict(
                    base=[0] * 6,
                    aligned=[0, 0, 0, y - base, 0, 0],
                    reverse=[0, 0, 0, y - base - 180 * np.sign(y), 0, 0],
                )
                variants.update(
                    {f"rsi{i}": r[3] for i, r in enumerate(suggest(o, read("pool")))}
                )
                results = {}
                for name, v in variants.items():
                    r = attempt(b, o, v)
                    results[name] = [r["reason"], r["audit_ok"], r["sim"], r["delta"]]
                print(json.dumps([idx, yaw, o, results]), file=f, flush=True)
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(test, range(4)))
