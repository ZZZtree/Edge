from .experience_tiers import Bank, freeze
from .tiers import Epoch, clock
import csv, sys, random, tempfile
from pathlib import Path
from hashlib import sha256


def main(out):
    src = Path(__file__).parent / "interaction/complex/rsi_bank/verified.jsonl"
    with tempfile.TemporaryDirectory() as tmp, open(out, "x", newline="") as file:
        m = freeze(src, tmp)
        w = csv.writer(file)
        w.writerow(["step", "tag", "mode", "us", "source_bytes", "hit", "digest"])
        tags = list(m)
        rng = random.Random(31)
        jobs = []
        for i in range(40):
            rng.shuffle(tags)
            for tag in tags:
                jobs.extend([tag] * 3)
        ctx = Epoch("rsi", "eval", "chain", 0, 1, ())
        banks = {
            k: Bank(m, tmp, b)
            for k, b in [
                ("cold", 22000),
                ("all", 70000),
                ("tier", 28000),
                ("equal", 42000),
                ("prefetch", 42000),
            ]
        }
        try:
            for i, tag in enumerate(jobs):
                order = list(banks)
                rng.shuffle(order)
                for mode in order:
                    b = banks[mode]
                    if mode == "cold":
                        b.pool.trim(0)
                    b.pool.stats.clear()
                    t = clock()
                    rows = b.lookup(
                        ctx,
                        tag,
                        jobs[i + 1] if i + 1 < len(jobs) else None,
                        mode == "prefetch",
                    )
                    elapsed = (clock() - t) / 1000
                    # Identical content audit outside foreground timing.
                    w.writerow(
                        [
                            i,
                            tag,
                            mode,
                            elapsed,
                            b.pool.used,
                            b.pool.stats["warm"],
                            sha256(repr(rows).encode()).hexdigest(),
                        ]
                    )
        finally:
            for b in banks.values():
                b.pool.close()


if __name__ == "__main__":
    main(sys.argv[1])
