"""Orin ablation: retain original A timing, monitor only B on paired layout 2."""
from pathlib import Path
import json
import sys
from .paired_success import fixture, demo, Journal, run
from . import table


def main(out):
    out.mkdir(exist_ok=False, parents=True)
    journal = Journal(out / "checkpoints.db")
    planner = demo.Brain()
    scene, seq = fixture(2)
    original = table.confirm

    def only_b(b, d, goal, initial, *args):
        if b.i == 5:
            return initial
        return original(b, d, goal, initial, *args)

    table.confirm = only_b
    try:
        with (out / "records.jsonl").open("x", encoding="utf8") as f:
            for mode in ("independent", "chain"):
                r = run(277, "pair", seq[:2], planner, journal, "2-" + mode, mode, True, scene)
                print(json.dumps(r, ensure_ascii=False), file=f, flush=True)
    finally:
        table.confirm = original
        planner.close()
        journal.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
