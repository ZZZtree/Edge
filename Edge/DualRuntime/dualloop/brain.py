import json, os, subprocess, threading, queue
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path.home() / "EdgeHarness-NDcwgT/v2.2-pool"


class Brain:
    def __init__(self):
        env = dict(os.environ, EDGE_BRAIN_LORA=str(ROOT / "brain9/v1/brain9.gguf"))
        self.log = open(ROOT / os.environ.get("DUAL_STD_LOG","dualloop/brain.log"), "w")
        self.worker = subprocess.Popen(
            ["bash", "v23/env.sh", str(ROOT / "dualloop/brain_worker.py")],
            cwd=BASE,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
        )
        self.lines = queue.Queue()

        def listen():
            try:
                for line in self.worker.stdout:
                    if line.startswith("@@"):
                        self.lines.put(json.loads(line[2:]))
                    else:
                        self.log.write(line)
            finally:
                self.lines.put(None)

        self.reader = threading.Thread(target=listen, daemon=True)
        self.reader.start()
        try:
            if not self.read(110)["ready"]:
                raise RuntimeError("Brain not ready")
        except BaseException:
            self.close()
            raise

    def read(self, timeout):
        msg = self.lines.get(timeout=timeout)
        if msg is None:
            raise RuntimeError("Brain exited, check brain.log")
        return msg

    def __call__(self, request):
        self.worker.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.worker.stdin.flush()
        try:
            return self.read(70)["plan"]
        except (queue.Empty, RuntimeError) as err:
            self.worker.stdin.close()
            raise RuntimeError("Brain offline, restart required") from err

    def close(self):
        self.worker.stdin.close()
        try:
            self.worker.wait(timeout=12)
        except subprocess.TimeoutExpired:
            self.worker.terminate()
            self.worker.wait(timeout=8)
        self.reader.join(3)
        self.log.close()
