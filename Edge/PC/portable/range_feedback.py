"""Save a separate revision after benchmarking; do not train on held-out audit flags."""

from range_prior import *


def stage():
    mem = json.loads((folder / "memory.json").read_text())
    seen = set(x["seed"] for x in mem)
    pending = []
    for f in sorted(folder.glob("confirm*.jsonl")):
        for row in map(json.loads, f.open()):
            assert row["seed"] not in seen
            seen.add(row["seed"])
            for z in row["safe"]["trace"]:
                ok = z["accept"] and row.get("commit", {}).get("accept", False)
                pending.append(dict(seed=row["seed"], o=row["o"], v=z["v"], passed=ok))
    (folder / "staged.json").write_text(json.dumps(mem + pending))
    assert estimate(row["o"], []) is None
    assert len(pending) == 141
    print(
        "new observations",
        len(pending),
        "sensor passes",
        sum(x["passed"] for x in pending),
    )
    print("old and new records", len(mem), len(mem + pending))


if __name__ == "__main__":
    stage()
