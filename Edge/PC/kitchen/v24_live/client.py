import json, socket, sys, time
from pathlib import Path


def call(name, *args):
    start = time.monotonic()
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5)
        s.connect(str(Path("v24") / name / "control.sock"))
        s.sendall(json.dumps(args).encode() + b"\n")
        result = json.loads(s.makefile("rb").readline())
    result["roundtrip_ms"] = round((time.monotonic() - start) * 1000, 3)
    return result


if __name__ == "__main__":
    reply = call(*sys.argv[1:])
    print(json.dumps(reply, ensure_ascii=False, indent=2))
    sys.exit(int("error" in reply))
