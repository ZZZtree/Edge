from adaptive_hand import *


def sweep():
    with (OUT / "adaptive.jsonl").open("w") as f:
        for i in [1, 21, 3, 20, 16]:
            b = Arm(i)
            try:
                for n, yaw in enumerate([-1, -15, 15, 30, -45, 60, 90, None]):
                    pos = [9, yaw is None, yaw or 0, -9, 10]
                    traces = []
                    for a in (0, 2, 1):
                        if a == 2 and abs(traces[0]["sensor"]["yaw"]) > 45:
                            continue
                        r = run_case(b, pos, 900 + i, a)
                        traces.append(r)
                        if r["accept"] or yaw is None:
                            break
                    print(
                        i,
                        yaw,
                        r["code"],
                        [q["reason"] for q in traces],
                        r["audit_ok"],
                        np.round(r["delta"]),
                        flush=True,
                    )
                    print(
                        json.dumps(dict(i=i, yaw=yaw, pos=pos, attempts=traces)),
                        file=f,
                        flush=True,
                    )
            finally:
                b.close()


if __name__ == "__main__":
    sweep()
