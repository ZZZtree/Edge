from angle_stats import *
import kitchen_video as k, range_run, subprocess as sp
from PIL import Image, ImageDraw
from sense3 import mj

D = Path.home() / "Downloads"
sizes.update(objects)
rows = {x["seed"]: x for x in read("pool")}
scores = {x["seed"]: x for x in data() if x["mode"] == "rank"}


def capture(seed, first=False, wide=False):
    r = rows[seed]
    s = scores[seed]
    b = AngleArm(r["i"])
    w, h = (952, 540) if wide else (632, 490)
    b.m.vis.global_.offwidth = 960
    b.m.vis.global_.offheight = 540
    rr = mj.Renderer(b.m, height=h, width=w)
    seq = []

    def snap(p):
        cam = mj.MjvCamera()
        mj.mjv_defaultCamera(cam)
        cam.lookat[:] = [0.555, -0.42, -0.126]
        cam.distance = 0.61
        cam.azimuth = 236
        cam.elevation = -23
        rr.update_scene(p.d, camera=cam)
        sc = rr.scene
        for g in sc.geoms[: sc.ngeom]:
            if g.objid == 3 and g.objtype == mj.mjtObj.mjOBJ_GEOM:
                g.rgba[:] = [0.6, 0.49, 0.37, 1]
        n = sc.ngeom
        k.decor(sc)
        for g in sc.geoms[n : sc.ngeom]:
            g.pos[1] = -0.84 - g.pos[1]
            g.pos[0] -= 0.11
        seq.append(
            (
                Image.fromarray(rr.render()),
                getattr(p, "stage", "start"),
                (p.d.xpos[b.obj] - b.origin) * 1000,
            )
        )

    class Movie(old):
        def test(self, commit=False):
            snap(self)
            z = super().test(commit)
            snap(self)
            return z

        def step(self, d, q):
            super().step(d, q)
            if (len(self.timings) + 1) % 40 == 0:
                snap(self)

    try:
        range_run.Servo = Movie
        o = reset(b, r["pos"], seed, r["arm"])
        assert o == r["o"]
        z = attempt(
            b,
            o,
            [0] * 6 if first else json.loads(s["selected"]),
            False if first else bool(s["win"]),
        )
        ref = r["first"] if first else s
        assert z["reason"] == ref["reason"] and bool(
            z["accept"] and z["audit_ok"]
        ) == bool(ref.get("win", False)), (seed, z["reason"])
        return seq, z, ref
    finally:
        range_run.Servo = old
        rr.close()
        b.close()


old = range_run.Servo
if __name__ == "__main__" and "check" in __import__("sys").argv:
    a, z, s = capture(8379300)
    for j in [0, 47, -1]:
        a[j][0].save(f"results/shot{j}.jpg")

names = dict(
    start="起始位置",
    approach="接近",
    descend="下降",
    close="闭合",
    lift="试提",
    carry="搬运",
    hold="保持",
)
labels = {
    "ok": "验收通过",
    "probe_failed": "试提失败",
    "pad_clearance": "指尖高度越界",
    "not_lifted": "未抬起",
    "tracking error": "轨迹跟踪偏差",
}
mint = "#64E5C4"
amber = "#FFBC78"
grey = "#ACBFCC"


def frame(items, j, title, sub, wide):
    im = Image.new("RGB", (1920, 840), "#0C1C29")
    g = ImageDraw.Draw(im)

    def tx(x, y, t, size, c="white", a="lm"):
        g.text((x, y), t, font=k.font(size), fill=c, anchor=a)

    tx(25, 43, title, 34)
    tx(1892, 43, sub, 26, mint, "rm")
    for col, (seq, z, s) in enumerate(items):
        x = 4 + col * (960 if wide else 640)
        w = seq[0][0].width
        pic, stage, d = seq[min(j, len(seq) - 1)]
        end = j >= len(seq) - 1 or not z["sim"]
        label = labels.get(z["reason"], "IK 未通过 · 未执行")
        color = mint if z["accept"] else amber
        text = (
            ["首次预演   /   直降", "第二次候选   /   斜向接近"][col]
            if wide
            else f"{s['angle']:+d}°    第 {s['attempts']} 个候选"
        )
        tx(x + 18, 111, text, 27)
        tx(
            x + w - 18,
            111,
            label if end else names[stage],
            25,
            color if end else grey,
            "rm",
        )
        im.paste(pic, (x, 144))
        tx(
            x + 16,
            721 if wide else 682,
            (
                f"抬升  {d[2]:+.0f} mm      横移  {d[0]:+.0f} mm"
                if z["sim"]
                else "无运动轨迹"
            ),
            26,
        )
        g.rectangle((x, 766, x + w - 1, 771), "#283F4E")
        if z["sim"]:
            g.rectangle(
                (x, 766, x + int((w - 1) * min(1, j / 91)), 771), color if end else mint
            )
    tx(24, 804, "MuJoCo    /    Marvin 右臂    ·    物体位移来自仿真测量", 22, grey)
    tx(
        1896,
        804,
        (
            "成功展示执行回放，失败展示末次预演或规划拒绝"
            if not wide
            else "同一初始状态    /    目标抬升和横移各 100 mm"
        ),
        22,
        grey,
        "rm",
    )
    return im


def render(wide):
    path = D / ("RSI-rescue.mp4" if wide else "RSI-36.mp4")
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
            "1920x840",
            "-r",
            "25",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(path),
        ],
        stdin=sp.PIPE,
    )
    try:
        for idx in range(1 if wide else 12):
            if wide:
                items = [capture(8379300, v, True) for v in [True, False]]
                title = "分层 RSI   /   同一物体，改变接近方向"
                sub = "直径 31 mm    ·    长度 101 mm    ·    摆角 −70°"
            else:
                seeds = sorted(
                    list(rows)[idx * 3 : idx * 3 + 3],
                    key=lambda n: abs(scores[n]["angle"]),
                )
                items = [capture(n) for n in seeds]
                r = rows[seeds[0]]
                a, b = objects[r["i"]]
                title = f'{idx+1:02d} / 12     直径 {a} mm    ·    长度 {b} mm    ·    台面偏移 ({r["pos"][3]:+d}, {r["pos"][4]:+d}) mm'
                sub = "分层 RSI    /    36 例中 15 例通过"
            length = max(len(a[0]) for a in items)
            for j in range(length):
                im = frame(items, j, title, sub, wide)
                if j == length - 1 and idx == 0:
                    im.save(
                        D / ("RSI-preview.jpg" if wide else "RSI-grid.jpg"), quality=94
                    )
                buf = im.tobytes()
                for _ in range(18 if j == 0 else 40 if j == length - 1 else 1):
                    proc.stdin.write(buf)
            print(path.name, idx, length, flush=True)
    finally:
        proc.stdin.close()
        assert proc.wait() == 0


if __name__ == "__main__" and "check" not in __import__("sys").argv:
    render(True)
    render(False)
