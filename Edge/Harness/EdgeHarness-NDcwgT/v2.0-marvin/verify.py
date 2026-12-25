"""Run via bash run.sh --verify. No vendor binary or hardware access."""

from marvin import Robot, Cycle, project16, ROOT
from camera import Camera
import numpy as np

r = Robot()
assert len(set(r.ids.values())) == 56
assert [len(r.tactile(s)) for s in "lr"] == [270, 270]
assert sorted([*r.touch_ids["l"], *r.touch_ids["r"]]) == list(range(540))
assert np.array_equal(r.m.sensor_adr, np.arange(540))
for n in r.names:
    lo, hi = r.bounds(n)
    q = r.target.copy()
    r.set_joint(n, lo + 0.45 * (hi - lo))
    assert (r.target != q).sum() <= 1
    assert r.m.actuator_trnid[r.ids[n], 0] == r.m.joint(n).id
    r.reset()
for bad in [float("nan"), float("inf"), 999]:
    before = r.target.copy()
    try:
        r.set_positions({"neck_2_joint": 0.1, "l_arm_joint1": bad})
    except ValueError:
        pass
    else:
        raise AssertionError("bad command accepted")
    assert np.array_equal(before, r.target)
try:
    Robot("real")
except NotImplementedError:
    pass
else:
    raise AssertionError("unexpected hardware backend")
assert project16(np.zeros(20)).shape == (16,)
r.grip("l", 1.0)
r.grip("r", 1.0)
for _ in range(130):
    r.step(5)
print("Finger feedback", *[round(r.positions()[s + "_if_pip_joint"], 3) for s in "lr"])
assert all(r.positions()[s + "_if_pip_joint"] > 0.25 for s in "lr")
r.reset()
cam = Camera(r)
try:
    for view in range(8):
        image = cam.render(view)
        assert image.shape == (540, 800, 3) and image.max() > image.min(), view
        print("view", view, "range", image.min(), image.max())
finally:
    cam.close()


def run():
    c = Cycle(r)
    while not c.tick():
        pass
    print(c.result())
    return c


assert run().result()["success"]
# Independent diagnostic: a wider approach changes the contact locations.
# This is deliberately not used for the default task or the benchmark.
r.path = np.loadtxt(ROOT / "touch_probe.csv", delimiter=",")
probe = run()
print("Native touch test", [r.m.sensor(i).name for i in sorted(probe.channels)])
assert probe.channels
print("PASS")
