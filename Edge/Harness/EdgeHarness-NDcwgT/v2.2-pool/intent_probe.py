"""Contrastive pairs, separate from motion trials. No answer passed to the model."""

import sys, tempfile
from pathlib import Path
from multi_report import write
from multi import Process

from intent_cases import PAIRS


def run(root):
    root.mkdir()
    rows = []
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        ring = Path(d) / "frames"
        with ring.open("wb") as f:
            f.truncate(64 * 540 * 800 * 3)
        proc = Process(root, ring)
        try:
            for pair in (0, 1):
                for i, (kind, left, right) in enumerate(PAIRS):
                    for expected, text in zip("AB", [left, right]):
                        proc.send(f"probe {pair} {text}")
                        tag, action, margin, saved = proc.recv().split()
                        if tag != "probe" or action not in ("A", "B"):
                            raise RuntimeError("invalid reply")
                        rows.append(
                            dict(
                                pair=i,
                                kind=kind,
                                text=text,
                                expected=expected,
                                head=pair,
                                action=action,
                                margin=margin,
                                saved=saved,
                            )
                        )
        finally:
            proc.close()
    write(root, "intent", rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
