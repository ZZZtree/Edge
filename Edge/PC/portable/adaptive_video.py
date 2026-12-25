from adaptive_hand import *
from kitchen_video import view, frame, D, sp
from brain_stack import read


def render(name, panels):
    w = 640 * len(panels)
    proc = sp.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{w}x360",
            "-r",
            "15",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(D / (name + ".mp4")),
        ],
        stdin=sp.PIPE,
    )
    for i in range(-10, max(map(len, panels)) + 30):
        proc.stdin.write(
            np.hstack([a[min(len(a) - 1, max(0, i))] for a in panels]).tobytes()
        )
    proc.stdin.close()
    assert proc.wait() == 0


def shot(i, yaw, old=False):
    row = next(x for x in read("adaptive") if x["i"] == i and x["yaw"] == yaw)
    b = Arm(i)
    b.seed = 900 + i
    b.reset(dict(pose=row["pos"]))
    b.m.vis.global_.offwidth = 960
    b.m.vis.global_.offheight = 540
    rr = mj.Renderer(b.m, height=540, width=960)
    seq = []

    def capture(p):
        t = round((p.d.time - b.d.time) * 1000)
        delta = (p.d.xpos[b.obj] - b.origin) * 1000
        seq.append([view(b, p.d, rr), getattr(p, "stage", "approach"), t, delta])

    class Movie(Guarded if old else Trial):
        def step(self, d, q):
            if len(self.timings) % 40 == 0:
                capture(self)
            super().step(d, q)

    try:
        if old:
            b.flat = False
            r = Movie(b, b.observe(b.d), "PDALXH")
            res = r.test()
            capture(r)
            title = "原方案  /  横放口红 · 侧握"
        else:
            a = 0 if len(row["attempts"]) == 1 else 2

            class Clip(Movie):
                def test(self, commit=False):
                    result = super().test(commit)
                    capture(self)
                    return result

            res = run_case(b, row["pos"], 900 + i, a, Clip)
            assert (
                res["audit_ok"]
                and res["accept"]
                and np.allclose(row["attempts"][-1]["delta"], res["delta"])
            )
            title = f"直径 {sizes[i][0]} mm    /    摆角 {yaw}°    /    " + (
                "两指捏" if res["code"][2] == "B" else "包握"
            )
    finally:
        rr.close()
        b.close()
    out = []
    for j, (pic, s, t, d) in enumerate(seq):
        label = (
            "预演中"
            if j < len(seq) - 1
            else "搬运通过" if res["audit_ok"] else "抓空中止"
        )
        names = dict(
            approach="接近",
            descend="下降",
            close="闭合",
            lift="试提 / 抬升",
            carry="横移",
            hold="保持",
        )
        data = frame(pic, title, names[s], t, d, label, "#ffc481" if old else "#80ede1")
        out.append(
            cv2.resize(
                np.frombuffer(data, np.uint8).reshape(540, 960, 3),
                (640, 360),
                interpolation=cv2.INTER_AREA,
            )
        )
    return out


if __name__ == "__main__":
    render("adaptive", [shot(1, -1, True), shot(1, -1)])
    render("thickness", [shot(1, 15), shot(3, 15)])
