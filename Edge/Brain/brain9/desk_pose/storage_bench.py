from store_engine import *
from concurrent.futures import ProcessPoolExecutor


def test(job):
    seed, n = job
    objects, bins = layout(seed, n == 3)
    logs = []
    t = time.monotonic()
    f, d, status = session(objects, bins, CASES[n - 1][1], logs.append)
    return dict(
        seed=seed,
        case=n,
        objects=objects,
        bins=bins,
        done=d,
        status=status,
        seconds=round(time.monotonic() - t, 2),
        trace=logs,
    )


if __name__ == "__main__":
    with ProcessPoolExecutor(int(sys.argv[1])) as pool:
        for r in pool.map(
            test,
            [(seed, n) for seed in range(1, int(sys.argv[2]) + 1) for n in range(1, 6)],
        ):
            print(json.dumps(r, ensure_ascii=False), flush=True)
