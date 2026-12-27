"""Line protocol. The native Brain9 backend runs in its own process and CUDA context."""

import json, sys, os
from pathlib import Path

home = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Path.cwd() / "rc365/brain9_v1"), str(home)]
os.environ["REQUEST_LOG"] = str(home / "dualloop" / os.environ.get("DUAL_REQ_LOG","planning.jsonl"))
import loop

assert Path(loop.__file__).parent.name == "brain9_v1"
from edgeharness import backend as e


def send(data):
    print("@@" + json.dumps(data, ensure_ascii=False), flush=True)


try:
    send({"ready": True})
    for i, line in enumerate(sys.stdin):
        req = json.loads(line)
        answer = e.ask(16, i, req["system"], req["text"], req["grammar"], None)
        send({"plan": answer})
finally:
    e.f.close()
    e.s.close()
    e.x.close()
