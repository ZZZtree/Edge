from angle_rsi import *
from motion.runtime import stream, Reject
import motion_test
from brain_stack import decode, match
from collections import Counter

p = Path("robot_bus/orin")


def replay(i):
    sizes.update(objects)
    b = AngleArm(i)
    rows = read("pool")
    try:
        for r in rows:
            if r["i"] != i:
                continue
            o = reset(b, r["pos"], r["seed"], r["arm"])
            assert o and o["flat"]; results_match = o == r["o"]
            if i == 93 and r["j"] == 0:
                for j, (rgb, z, *_) in enumerate(b.capture(b.d)):
                    (p / f"cam{j}.bin").write_bytes(
                        rgb.tobytes() + z.astype("float32").tobytes()
                    )
            proposals = suggest(o, [h for h in rows if h["i"] != i])
            results = {}
            for mode, vs in [
                ("straight", [[0, 0, 0, s * 4, s * 3, s * 1.5] for s in [-1, 1]]),
                ("rank", [v for _, _, _, v in proposals]),
            ]:
                log = []
                for v in [[0] * 6] + vs:
                    z = attempt(b, o, v)
                    log.append(z["reason"])
                    if z["accept"] or z["reason"] == "target_changed":
                        break
                results[mode] = dict(ok=z["accept"] and z["audit_ok"], trace=log)
            print(
                json.dumps(dict(same=results_match,seed=r["seed"], angle=r["pos"][2], **results)),
                flush=True,
            )
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(replay, objects))
