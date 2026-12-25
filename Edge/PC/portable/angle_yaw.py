from angle_rsi import *


def extra(i):
    sizes.update(objects)
    b = AngleArm(i)
    try:
        with (dest2 / f"yaw{i}.jsonl").open("w") as f:
            for r in read("pool"):
                if r["i"] != i:
                    continue
                o = reset(b, r["pos"], r["seed"], r["arm"])
                assert o == r["o"]
                configure(b, o, 2)
                residual = o["yaw"] - b.config[0]
                tests = []
                for scale in [0.55, 1]:
                    v = [0, 0, 0, scale * residual, 0, 0]
                    tests.append(dict(param=v, z=attempt(b, o, v)))
                print(json.dumps(dict(seed=r["seed"], tests=tests)), file=f, flush=True)
    finally:
        b.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(extra, objects))
