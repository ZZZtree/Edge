"""Render a separate, verified replay, keeping video encoding out of timing trials."""

from loop import *
from PIL import Image, ImageFont, ImageDraw
from concurrent.futures import Future
from functools import lru_cache


@lru_cache(None)
def font(size, bold=False):
    return ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-"
        + ("Bold" if bold else "Regular")
        + ".ttc",
        size,
        index=2,
    )


def frame(cam, a, root, num):
    t = a.i / 200
    im = Image.new("RGB", (1152, 648), "#101f33")
    im.paste(Image.fromarray(cam.render(1)), (0, 64))
    d = ImageDraw.Draw(im)
    navy = "#101f33"
    teal = "#5dedd1"
    muted = "#a6bfd3"
    orange = "#ffc080"

    def txt(x, y, text, size=18, color="white", bold=False):
        d.text((x, y), text, font=font(size, bold), fill=color)

    txt(24, 12, "EdgeHarness    /    Marvin 双臂搬运", 24, "white", True)
    txt(557, 16, f"MuJoCo    ·    {t:05.2f} s", 19, muted)
    txt(823, 16, "D    提前一步 + 轨迹复用", 20, teal, True)
    txt(824, 78, "当前动作", 16, muted)
    stage = (
        a.stage
        if not a.moving
        else ["左侧检查", "返回中心", "右侧检查", "返回中心", "移到放置点"][a.segment]
    )
    txt(823, 103, stage, 26, "white", True)
    txt(824, 162, "物块实际横向位置", 16, muted)
    y_mm = a.r.d.body("payload").xpos[1] * 1000
    txt(824, 187, f"{y_mm:+.1f} mm", 25, teal, True)

    def at(y):
        return 975 + 4.0 * y

    d.line((835, 257, 1115, 257), fill=muted, width=2)
    for x in [-28, 0, 28]:
        d.line((at(x), 252, at(x), 262), fill="white", width=2)
        txt(at(x) - 15, 268, str(x), 14, muted)
    y = at(y_mm)
    d.ellipse((y - 7, 250, y + 7, 264), fill=teal)
    y = at(a.goals[-1])
    d.polygon([(y - 7, 234), (y + 7, 234), (y, 245)], fill=orange)
    txt(824, 302, "最终放置目标", 16, muted)
    txt(824, 325, ("+28  →  −16 mm" if a.version else "+28 mm"), 22, orange, True)
    txt(824, 395, "缓存与执行检查", 16, muted)
    for i, (label, ready) in enumerate(
        [
            ("复用已计算的中心姿态", a.i > 1100),
            ("收到放置目标变更", bool(a.version)),
            ("旧目标失效", bool(a.stale)),
            ("新目标通过版本检查", len(a.used) == 5),
        ]
    ):
        c = teal if ready else "#7992a6"
        d.ellipse((826, 444 + i * 36, 835, 453 + i * 36), fill=c)
        txt(846, 433 + i * 36, label, 17, c)
    txt(
        24,
        610,
        "离线物理回放    /    双手夹持  ·  左右检查  ·  途中变更放置点",
        16,
        muted,
    )
    d.rectangle((800, 602, 1152, 606), fill="#2d4860")
    d.rectangle((800, 602, 800 + 352 * t / 12, 606), fill=teal)
    im.save(root / f"{num:04d}.jpg", quality=91)


class Offline:
    def submit(self, fn, key):
        result = Future()
        result.set_result(fn(key))
        return result


if __name__ == "__main__":
    import sys

    root = Path(sys.argv[1])
    ref = next(
        d
        for d in (json.loads(f.read_text()) for f in sorted(root.glob("*-1-D.json")))
        if d["wait_steps"] == 0
    )
    out = root / "frames"
    out.mkdir(exist_ok=True)
    init_worker()
    robot = TableRobot()
    cam = Camera(robot)
    try:
        a = Loop(robot, cam, Offline(), "D", True, clock())
        for step in range(1, 2401):
            done = a.tick()
            if 1000 <= a.i <= 1600 and step % 8 == 0:
                a.feedback(cam.render())
            if step % 8 == 0:
                frame(cam, a, out, step // 8)
        assert done and json.loads(json.dumps(a.used)) == ref["used"]
        score = a.score()
        assert all(ref[k] == v for k, v in score.items()), (ref["landing_mm"], score)
        print("PASS 300 frames, matched target hashes and all scoring fields", score)
    finally:
        cam.close()
