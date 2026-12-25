from pathlib import Path
from collections import Counter
import json

for d in (Path("results"), Path("results/orin_pose")):

    def rows(p):
        return [json.loads(l) for f in d.glob(p + "[0-3].jsonl") for l in f.open()]

    a = rows("pose")
    p = rows("path")
    print(d, len(a), len(p), Counter((v[3], v[4], v[5]) for v in p))
    hits = Counter()
    for i, y, o, r in a:

        def ok(n):
            return r[n][0] == "ok" and r[n][1]

        old = next(
            (
                v[1]
                for n, v in r.items()
                if n in ("base", "rsi0", "rsi1") and v[0] == "ok"
            ),
            False,
        )
        checked = any(map(ok, ["base", "rsi0", "rsi1"]))
        new = abs(o["yaw"]) > 7 and any(
            v[5] == "ok" and v[6] for v in p if v[:2] == [i, y]
        )
        for name, val in zip(
            ["base", "old", "checked", "plus", "all"],
            [ok("base"), old, checked, checked or new, True],
        ):
            hits[name, abs(y) > 30] += int(val)
        if new and not checked:
            print("gain", i, y)
    print(hits)
