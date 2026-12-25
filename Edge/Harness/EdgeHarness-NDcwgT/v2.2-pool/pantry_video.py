"""Offline rendering of the recorded joint states, no model latency added."""

from pantry import Kitchen, Move, NAMES, mj, np
from pantry_view import View
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import subprocess, sys, json, os
from functools import lru_cache


@lru_cache(None)
def font(n, bold):
    if os.name == "nt":
        path = "C:/Windows/Fonts/msyh" + ("bd" if bold else "") + ".ttc"
        return ImageFont.truetype(path, n)
    return ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-"
        + ("Bold" if bold else "Regular")
        + ".ttc",
        n,
        index=2,
    )


def movie(root, out, mode="G"):
    config = json.loads((root / "plan.json").read_text(encoding="utf8"))
    rows = [
        v
        for v in json.loads((root / "moves.json").read_text(encoding="utf8"))
        if v["mode"] == mode
    ]
    r = Kitchen(tuple(config["layout"]))
    camera = View(r)
    enc = subprocess.Popen(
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
            "1216x688",
            "-r",
            "25",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        for i, row in enumerate(rows):
            poses = np.load(root / (row["trial"] + ".npy"))
            phases = Move(r, (row["item"], row["src"], row["dst"])).phases
            for j in range(1, len(poses), 2):
                tick = (j + 1) * 8
                r.d.qpos[:] = poses[j]
                mj.mj_forward(r.m, r.d)
                im = Image.new("RGB", (1216, 688), "#112532")
                d = ImageDraw.Draw(im)
                teal = "#79e6ca"
                muted = "#adc3cd"

                def text(x, y, v, n=18, c="white", b=False):
                    d.text((x, y), v, fill=c, font=font(n, b))

                text(22, 16, "EdgeHarness    /    厨房台面整理", 27, "white", True)
                text(824, 23, "ORIN     /     MARVIN     /     MUJOCO", 18, teal, True)
                im.paste(Image.fromarray(camera.render()), (20, 72))
                im.paste(
                    Image.fromarray(camera.render(1)).resize(
                        (356, 240), Image.Resampling.LANCZOS
                    ),
                    (840, 72),
                )
                text(
                    840,
                    330,
                    f"搬运  {i+1:02d} / {len(rows):02d}      "
                    + next(v[4] for v in phases[1:] if tick <= v[0]),
                    21,
                    teal,
                    True,
                )
                for k, v in enumerate(rows):
                    y = 381 + 44 * k
                    active = k == i
                    if active:
                        d.rounded_rectangle(
                            (837, y - 6, 1195, y + 29), 7, fill="#205058"
                        )
                    text(
                        854,
                        y,
                        f"{k+1:02d}    {NAMES[v['item']]}盒       {v['src']+1}  →  {v['dst']+1}",
                        18,
                        "white" if active else muted,
                        active,
                    )
                    if k < i or (active and tick == 2400):
                        text(1093, y, f"{v['error_mm']:.2f} mm", 16, teal)
                text(
                    838,
                    578,
                    "目标   "
                    + "   ".join(NAMES[v] for v in config["target"][:3])
                    + "   空位",
                    17,
                    muted,
                )
                text(
                    20,
                    634,
                    f"第 {mode} 组    /    仿真姿态回放    ·    2 倍速    ·    右上为跟随视角",
                    18,
                    muted,
                )
                text(
                    1017,
                    634,
                    f"{i*12+tick/200:05.2f} / {12*len(rows)} s",
                    20,
                    "white",
                    True,
                )
                d.rectangle((20, 673, 1196, 677), fill="#314c59")
                d.rectangle(
                    (20, 673, 20 + 1176 * (i + tick / 2400) / len(rows), 677), fill=teal
                )
                if i == 0 and j == 161:
                    im.save(out.with_suffix(".png"))
                enc.stdin.write(im.tobytes())
        for _ in range(25):
            enc.stdin.write(im.tobytes())
    finally:
        camera.close()
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    movie(Path(sys.argv[1]), Path(sys.argv[2]))
