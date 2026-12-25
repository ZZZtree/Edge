from angle_arm import *
from risk_rank import metrics

dest2 = OUT / "angles"
dest2.mkdir(exist_ok=True)


def attempt(b, o, param, commit=False, hand=None, *, carry=True, servo=None):
    side, roll, dp, dy, dx, dz = param
    k = configure(b, o, 2, hand=hand)
    y, p, x, z = b.config

    def R(p, r):
        return pitch(p) @ Rot.from_euler("x", r, degrees=True).as_matrix()

    old = R(p, 0)
    new = R(p + dp, roll)
    anchor = np.array([x * 1000, 31 if k == "B" else 11, -z * 1000])
    diff = new @ old.T @ anchor - anchor
    pads = tips(b, b.pre)
    floor = lambda rot: -min((t @ rot.T)[:, 2].min() for t in pads)
    height = floor(new) + np.clip(
        z * 1000 - floor(old) + dz, 2, max(2, o["size_mm"][2] * 0.65)
    )
    obs = o
    b.lateral = diff[1] / 1000
    b.roll = roll
    b.side = side
    return execute(b, obs, [y + dy, p + dp, x * 1000 + diff[0] + dx, height, 0], commit, hand=hand, carry=carry, servo=servo)


def scene_data(i, j):
    seed = 837000 + i * 10 + j // 3
    rng = np.random.default_rng(seed)
    pos = [
        j // 3,
        False,
        [-70, -30, -52, 30, 52, 70][j],
        *rng.integers(-48, 49, 2).tolist(),
    ]
    return seed * 10 + j, pos, rng.uniform(-0.06, 0.06, 7).tolist()


def worker(i):
    sizes.update(objects)
    b = AngleArm(i)
    try:
        with (dest2 / f"pool{i}.jsonl").open("w") as f:
            for j in range(6):
                seed, pos, arm = scene_data(i, j)
                o = reset(b, pos, seed, arm)
                assert o and o["flat"]
                row = dict(seed=seed, i=i, j=j, pos=pos, o=o, arm=arm, tests={})
                for family in ["straight", "side", "wrist", "both"]:
                    group = []
                    for sign in [-1, 1]:
                        v = [
                            sign * 34 if family in ["side", "both"] else 0,
                            sign * 9 if family in ["wrist", "both"] else 0,
                            sign * 6 if family in ["wrist", "both"] else 0,
                            sign * 4,
                            sign * 3,
                            sign * 1.5,
                        ]
                        group.append(dict(param=v, z=attempt(b, o, v)))
                    row["tests"][family] = group
                row["first"] = attempt(b, o, [0] * 6)
                print(json.dumps(row), file=f, flush=True)
    finally:
        b.close()
    print(i, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker, objects))
