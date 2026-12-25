from brain_link import *
import cv2, numpy as np

paired = "--pair" in sys.argv
dest = out / "paired" if paired else out
dest.mkdir(exist_ok=True)
c = connect()
s = c.open_sftp()
d = "portable/results/brain3load/"
if "brain3load" not in s.listdir("portable/results"):
    s.mkdir(d)
img = cv2.imread(str(out / "scene20.jpg"))[:, :, ::-1]
np.save(
    out / "rgb.npy",
    np.stack([cv2.resize(x, (800, 540)) for x in np.split(img, 3, axis=1)]),
)
native = list(
    map(
        json.loads, (out / "plans_native.jsonl").read_text(encoding="utf8").splitlines()
    )
)
req = list(
    map(json.loads, (out / "plans.jsonl").read_text(encoding="utf8").splitlines())
)
items = (
    [
        next(
            v
            for r, v in zip(req, native)
            if r.get("key") == [20, 6] and r["mode"] == mode
        )
        for mode in ["full", "short"]
    ]
    if paired
    else [native[2]]
)
(dest / "prompt.json").write_text(json.dumps(items), encoding="utf8")
for f in ["rgb.npy", "prompt.json"] + ["s%d.wav" % i for i in range(6)]:
    s.put(str((dest if f == "prompt.json" else out) / f), d + f)
s.put("brain_load.py", "portable/brain_load.py")
_, o, err = c.exec_command("bash ~/portable/watch.sh brain_load 2>&1")
log = o.read().decode(errors="replace")
(dest / "load.log").write_text(log, encoding="utf8")
print(log[-1200:])
for f in ["asr.json", "load.jsonl", "native.jsonl"]:
    if f in s.listdir(d):
        s.get(d + f, str(dest / f))
s.get("portable/results/brain_load.stats", str(dest / "load.stats"))
s.close()
c.close()
assert "DONE" in log
