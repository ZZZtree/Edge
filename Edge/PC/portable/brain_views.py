from brain_execute import *


class Film(Program):
    def tracking_error(self):
        if self.stage in ["close", "lift", "hold"]:
            self.shots.append(np.hstack([x[0] for x in self.b.capture(self.d)]))
        return super().tracking_error()


for i, n, k in [(1, 6, "B"), (1, 9, "A")]:
    b = RGBBench(i)
    b.seed = 100 * n + i
    b.reset(dict(pose=pose(i, n)))
    p = Film(b, b.observe(b.d), "PD" + k + "LXH")
    p.shots = [np.hstack([x[0] for x in b.capture(b.d)])]
    result = p.test()
    print(n, result["reason"], result["audit_ok"])
    cv2.imwrite(str(OUT / f"views{n}.jpg"), np.vstack(p.shots)[:, :, ::-1])
    b.close()
