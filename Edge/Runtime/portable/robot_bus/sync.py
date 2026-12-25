from angle_rsi import *
import range_run
from brain_stack import decode, match
from collections import Counter

p = Path("robot_bus")
sizes.update(objects)
b = AngleArm(93)
seed, pos, arm = scene_data(93, 1)
o = reset(b, pos, seed, arm)
trace = []


class Capture(range_run.Servo):
    def step(self, d, q):
        super().step(d, q)
        trace.append(d.qpos[27:54].copy())


range_run.Servo = Capture
try:
    z = attempt(b, o, [0] * 6)
    assert z["audit_ok"] and z["accept"]
finally:
    b.close()
a = np.array(trace)
np.save(p / "joint.npy", a)
rng = np.random.default_rng(81)
# simulation ms. Frame acquisition + delivery jitter, independent of joint state.
t = np.arange(50, len(a) - 60, 33)
c = np.stack([t, t + rng.integers(-3, 4, len(t)), t + rng.integers(-3, 4, len(t))])
arr = c + rng.integers(1, 19, c.shape)
for mode in ["latest", "aligned"]:
    errors = []
    span = []
    wait = []
    for j, k in enumerate(t):
        now = arr[0, j] + (20 if mode == "aligned" else 0)
        views = [int(x[y <= now][-1]) for x, y in zip(c, arr) if np.any(y <= now)]
        if len(views) < 3 or (mode == "aligned" and max(views) - min(views) > 8):
            continue
        span.append(max(views) - min(views))
        wait.append(now - k)
        pred = []
        for period, sl in [(5, slice(0, 7)), (10, slice(7, None))]:
            end = (now - 2) // period * period
            if mode == "latest":
                pred.extend(a[end, sl])
            else:
                left = k // period * period
                assert left + period <= end
                pred.extend(
                    a[left, sl]
                    + (a[left + period, sl] - a[left, sl]) * ((k - left) / period)
                )
        errors.append(np.max(np.abs(a[k] - pred)))
    print(
        mode,
        len(span),
        len(t),
        "p95 span_ms, max_joint_error_rad, age_ms",
        np.percentile([span, errors, wait], 95, axis=1),
    )
rows = list(map(json.loads, Path("results/brain3/language.jsonl").open()))
print(Counter((r["goal"], match(decode(r["raw"]), r["goal"])) for r in rows))
