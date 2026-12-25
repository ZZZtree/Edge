import psutil
import subprocess as sp, sys, time, os, re, json
from pathlib import Path

name = sys.argv[1]
if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
    raise ValueError("invalid run name")
out = Path("v24") / name
env = dict(
    os.environ,
    PYTHONPATH=os.getcwd()
    + "/sensors:"
    + os.getcwd()
    + "/perf:"
    + os.getcwd()
    + ":"
    + os.getcwd()
    + "/deps",
    MUJOCO_GL="egl",
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    LD_LIBRARY_PATH=os.getcwd()
    + "/deps/mujoco:"
    + os.getcwd()
    + "/vosk:/usr/local/cuda/lib64:"
    + os.path.expanduser("~/llama.cpp/build/bin")
    + ":"
    + os.getenv("LD_LIBRARY_PATH", ""),
)

if name.startswith("fixed"):
    env["FIX32"] = "1"
env["BASE"] = "0"
env["FAST_TOUCH"] = "1"
mode = sys.argv[2]
if mode not in ("solo", "copy", "share", "pin", "cache", "aligned", "paced", "repeat"):
    raise ValueError(mode)
for key in ("PARTITION", "SPLIT64", "KEEP_PREFIX", "FIX32", "SENSOR_EXE"):
    env.pop(key, None)
if mode in ("aligned", "paced"):
    env["SENSOR_EXE"] = "sensors/aligned"
env["STREAM"] = mode if mode in ("copy", "solo") else "share"
if mode in ("pin", "cache", "paced"):
    env["PARTITION"] = "1"
if mode == "cache":
    env["KEEP_PREFIX"] = "1"
if out.exists():
    raise FileExistsError(out)
with open(str(out) + ".log", "w") as log, open(str(out) + ".jsonl", "w") as fp:
    t = sp.Popen(["tegrastats", "--interval", "250"], stdout=sp.PIPE, text=True)
    try:
        if env.get("PARTITION"):
            os.sched_setaffinity(0, set(range(4, 11)))
        p = sp.Popen(
            ["/usr/bin/python3", "-u", "v24/service.py", str(out), *sys.argv[3:]],
            env=env,
            stdout=log,
            stderr=log,
        )
        for line in t.stdout:
            if p.poll() != None:
                break
            row = {"time": time.monotonic(), "soc": line.strip()}
            for i, pid in enumerate(
                [p.pid] + [child.pid for child in psutil.Process(p.pid).children()]
            ):
                d = Path("/proc") / str(pid)
                try:
                    if i and (d / "comm").read_text().strip() in ("joint", "aligned"):
                        row["stream_rss"] = (
                            int((d / "statm").read_text().split()[1])
                            * os.sysconf("SC_PAGE_SIZE")
                            / 1048576
                        )
                        continue
                    stats = {
                        k: int(v)
                        for k, v in re.findall(
                            r"^(VmRSS|Threads|VmHWM|RssAnon|RssFile|RssShmem|VmSwap):\s+(\d+)",
                            (d / "status").read_text(),
                            re.M,
                        )
                    }
                    tasks = {}
                    for j in (d / "task").iterdir():
                        a = (j / "stat").read_text().rsplit(")", 1)[1].split()
                        tasks[j.name] = int(a[11]) + int(a[12])
                    stats["ticks"] = tasks
                    row["sim" if not i else "worker"] = stats
                except OSError:
                    pass
            print(json.dumps(row), file=fp, flush=True)
    finally:
        t.terminate()
        t.wait()
    sys.exit(p.wait())
