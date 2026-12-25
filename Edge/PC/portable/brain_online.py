"""Prospective online run. v3 uses new trials only, both strategies on learning and validation, frozen before test."""

from brain_execute import *
import shutil


def main():
    db = OUT / "online.db"
    shutil.copyfile(OUT / "experience.db", db)
    m = Memory(db)
    m.activate(2)
    sizes[34] = (30, 120)
    # Calibrate only on two new placements, then validate on two other placements.
    with (OUT / "adapt.jsonl").open("w") as f:
        for n in [20, 21, 22, 23]:
            b = RGBBench(34)
            b.reset(dict(pose=pose(34, n)))
            b.seed = n * 100 + 34
            try:
                o = b.observe(b.d)
                opt = [Program(b, o, "PD" + k + "LXH").test() for k in "AB"]
                phase = "learn" if n < 22 else "validate"
                m.log(str([34, n]), group(o), phase, *(v["accept"] for v in opt))
                print(
                    json.dumps(
                        dict(n=n, phase=phase, bucket=group(o), obs=o, options=opt)
                    ),
                    file=f,
                )
            finally:
                b.close()
    m.promote(3)
    print(list(m.db.execute("select * from policy where ver=3")), flush=True)
    m.db.close()
    m = Memory(db)
    state = {}

    def requests():
        yield dict(text="只观察", goal="I")
        for i, n in [
            (34, 25),
            (34, 26),
            (34, 27),
            (34, 28),
            (34, 29),
            (1, 31),
            (20, 32),
            (21, 33),
            (13, 34),
        ]:
            b = RGBBench(i)
            b.seed = n * 100 + i
            b.reset(dict(pose=pose(i, n)))
            try:
                t = now()
                obs = b.observe(b.d)
                state.update(b=b, t=t, o=obs)
                yield dict(text=command(dict(obs=obs), "short"), goal="X", key=[i, n])
            finally:
                b.close()

    with (OUT / "online.jsonl").open("w") as f:

        def reply(j, r, raw):
            if not j:
                return
            b = state["b"]
            o = state["o"]
            rt = 1000 * (now() - state["t"])
            res = execute(m, b, r, raw)
            elapsed = (now() - state["t"]) * 1000
            m.activate(2)
            old = route(m, decode(raw), o, "X")
            m.activate(3)
            b.reset(dict(pose=pose(*r["key"])))
            prior = Program(b, o, old).test() if old else None
            print(
                json.dumps(
                    dict(
                        key=r["key"],
                        sensor_and_request=rt,
                        elapsed=elapsed,
                        prior=prior,
                        **res
                    )
                ),
                file=f,
                flush=True,
            )

        run(requests(), "live3", reply)


if __name__ == "__main__":
    main()
