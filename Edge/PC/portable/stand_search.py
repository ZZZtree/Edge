from upright import trial
from BrainDesk import Desk
from angle_rsi import attempt, detect
from concurrent.futures import ProcessPoolExecutor
import json


def job(arg):
    yaw, dz = arg
    layout = [[15, 10, yaw], [-145, -105, 24], [145, -100, 18], [-145, 105, 68]]
    b = Desk(layout, 0)
    try:
        o = detect(b.capture(b.d), b.seed, 0.255, True)
        b.carry_requested = False
        res = attempt(b, o, [0, 0, 0, 0, 0, dz], True, carry=False)
        out = {}
        if res["audit_ok"] and res["accept"]:
            for s in [8, 14, 0, 24, -10, 35]:
                z = trial(b, -1, s, 0.015)
                out[s] = z
                if z == "upright":
                    break
        print(json.dumps([yaw, dz, res["reason"], res["audit_ok"], out]), flush=True)
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as p:
        list(
            p.map(
                job,
                [(a, z) for a in [0, -18, 15, -30, 30] for z in [0, 1, -1, 2, -2, 3]],
            )
        )
