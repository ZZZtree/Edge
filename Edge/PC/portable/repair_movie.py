from repair_live import *
from adaptive_video import render, view, frame
from sense3 import mj, cv2


def movie(repaired):
    sizes.update(fresh)
    b = RepairArm(55)
    row = next(
        x
        for x in map(json.loads, (root / "fresh_55.jsonl").open())
        if x["seed"] == 625504
    )
    b.m.vis.global_.offwidth = 960
    b.m.vis.global_.offheight = 540
    rr = mj.Renderer(b.m, height=540, width=960)
    seq = []

    def shot(p, last):
        t = round((p.d.time - b.d.time) * 1000)
        delta = (p.d.xpos[b.obj] - b.origin) * 1000
        title = "调整抓点 + 视觉纠偏" if repaired else "原抓点  /  直径 49 mm"
        label = ("搬运通过" if repaired else "试提失败") if last else "同一初始状态"
        s = dict(
            approach="接近",
            descend="下降",
            close="闭合",
            lift="试提",
            carry="横移",
            hold="保持",
        )
        data = frame(
            view(b, p.d, rr),
            title,
            s[p.stage],
            t,
            delta,
            label,
            "#80ede1" if repaired else "#ffc481",
        )
        seq.append(
            cv2.resize(
                np.frombuffer(data, np.uint8).reshape(540, 960, 3),
                (640, 360),
                interpolation=cv2.INTER_AREA,
            )
        )

    class Clip(Servo):
        def step(self, d, q):
            if len(self.timings) % 40 == 0:
                shot(self, False)
            super().step(d, q)

        def test(self, commit=False):
            result = super().test()
            shot(self, True)
            return result

    try:
        b.shift = b.axis = 0
        r = (
            test(b, row, "miss", Clip)
            if repaired
            else run_case(b, row["pose"], row["seed"], 0, Clip)
        )
        ref = row["result"] if repaired else row["trials"]["0"]
        assert r["reason"] == ref["reason"] and np.allclose(r["delta"], ref["delta"])
        return seq
    finally:
        rr.close()
        b.close()


if __name__ == "__main__":
    render("repair49", [movie(False), movie(True)])
