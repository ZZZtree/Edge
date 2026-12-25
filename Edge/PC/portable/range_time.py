from range_safe import *


def main():
    mem = history()
    sizes.update(new)
    with (folder / "timed.jsonl").open("w") as f:
        for i in new:
            b = RepairArm(i)
            try:
                rows = list(map(json.loads, (folder / f"confirm{i}.jsonl").open()))
                observe(b, rows[0]["pos"], rows[0]["seed"])
                for n in [1, 5]:
                    r = rows[n]
                    modes = ["geo", "safe", "clip"]
                    shift = (i + n) % 3
                    for mode in modes[shift:] + modes[:shift]:
                        t = time.perf_counter()
                        o = observe(b, r["pos"], r["seed"])
                        res = guarded_search(b, o, mem, mode, r["seed"])
                        elapsed = 1000 * (time.perf_counter() - t)
                        assert [z["reason"] for z in res["trace"]] == [
                            z["reason"] for z in r[mode]["trace"]
                        ]
                        print(
                            json.dumps(
                                dict(
                                    seed=r["seed"],
                                    mode=mode,
                                    elapsed=elapsed,
                                    prep=res["prep"],
                                    tries=len(res["trace"]),
                                )
                            ),
                            file=f,
                            flush=True,
                        )
            finally:
                b.close()


if __name__ == "__main__":
    main()
