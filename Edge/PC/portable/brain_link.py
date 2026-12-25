import paramiko, os, json, time, sys
from pathlib import Path

out = Path("results/brain3")


def connect():
    c = paramiko.SSHClient()
    c.load_system_host_keys()
    c.connect(
        os.environ["ROCK_HOST"],
        username="rock",
        password=os.environ["ROCK_PASSWORD"],
        timeout=8,
    )
    return c


def run(req, name, on_reply=None):
    c = connect()
    s = c.open_sftp()
    s.put("brain_orin.py", "portable/brain_orin.py")
    ch = c.get_transport().open_session()
    ch.set_combine_stderr(True)
    ch.settimeout(95)
    ch.exec_command("bash ~/portable/watch.sh brain_orin")
    data = ch.makefile("r")
    try:
        with (out / (name + ".jsonl")).open("w", encoding="utf8") as f:
            for i, r in enumerate(req):
                t = time.perf_counter()
                ch.sendall((json.dumps(dict(r, id=i)) + "\n").encode())
                while True:
                    l = data.readline()
                    if not l:
                        raise RuntimeError("Orin disconnected")
                    if l.startswith("OUT="):
                        break
                    if "error" in l.lower():
                        print(l, flush=True)
                raw = json.loads(l[4:])
                print(i, raw, flush=True)
                print(
                    json.dumps(
                        dict(r, raw=raw, rtt_ms=(time.perf_counter() - t) * 1000)
                    ),
                    file=f,
                    flush=True,
                )
                if on_reply:
                    on_reply(i, r, raw)
        ch.shutdown_write()
        assert ch.recv_exit_status() == 0
    finally:
        s.get(
            "portable/results/brain3_calls.jsonl", str(out / (name + "_native.jsonl"))
        )
        s.get("portable/results/brain_orin.stats", str(out / (name + ".stats")))
        s.close()
        c.close()


if __name__ == "__main__":
    run(
        [
            dict(text=t)
            for t in [
                "红色目标20x20x80毫米，抓起来抬高10厘米再向右移动10厘米并保持",
                "暂停",
                "只观察",
                "抓起红色物体，抬高后保持，尺寸45x45x95mm",
            ]
        ],
        "pilot",
    )
