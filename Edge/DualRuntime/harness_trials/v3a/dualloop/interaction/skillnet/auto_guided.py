"""One-command runner. Live mode expects the installed Orin Brain9 environment.
Use --replay DIR for saved teacher decisions instead of starting the teacher."""

import argparse, subprocess, sys, shutil, os
from pathlib import Path


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    out = args.out.absolute()
    module = "dualloop.interaction.skillnet."

    def process(*cmd):
        subprocess.run([sys.executable, "-B", *cmd], check=True)

    def stage(op):
        process("-m", module + "guided", str(args.source.absolute()), str(out), str(op))

    if out.exists():
        raise FileExistsError("use a fresh destination")
    stage("init")
    for i in range(1, 4):
        if args.replay:
            shutil.copyfile(args.replay / f"advice{i}.json", out / f"advice{i}.json")
        else:
            process("-m", module + "coach", str(out), str(i))
        stage(i)
    stage("test")
    process("-m", module + "report_guided", str(out))


if __name__ == "__main__":
    run()
