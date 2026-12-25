from cleanup import *
from camera import Camera


class View(Camera):
    def render(self, index=0, *, out=None):
        c = mj.MjvCamera()
        mj.mjv_defaultCamera(c)
        x, y, z, d, az, el = [
            (0.47, 0.05, 0.01, 2.76, 180, -22),
            (0.61, self.r.d.qpos[0], -0.026, 1.13, 158, -29),
            (0.594, 0, 0, 2.53, 180, -90),
            (0.55, 0, -0.08, 2.35, 180, -11),
        ][index]
        c.lookat[:] = [x, y, z]
        c.distance = d
        c.azimuth = az
        c.elevation = el
        self.renderer.update_scene(self.r.d, camera=c, scene_option=self.opt)
        return (
            self.renderer.render(out=out) if out is not None else self.renderer.render()
        )

    def observe(self):
        a = detect(self.render(3))
        b = detect(self.render(2))
        f = 270 / math.tan(math.radians(self.r.m.vis.global_.fovy) / 2)
        items = {}
        for i, (x, y, n) in b.items():
            depth = 2.53 + 0.065 - (LEVEL if x > 400 + 0.8 * f / 2.59 else 0)
            items[i] = (0.594 + (y - 269.5) * depth / f, (x - 399.5) * depth / f)
        return items, sorted(set(b) - set(a))


def detect(im):
    r, g, b = im.astype("float32").transpose(2, 0, 1)
    masks = [
        (r > 120) & (b > r * 0.7) & (b < r * 1.1) & (g < 22),
        (r < 22) & (g > 100) & (b > 100) & (b > g * 0.9) & (g > b * 0.85),
        (g < 22) & (r > b * 0.22) & (r < b * 0.52) & (b > 110),
    ]
    ans = {}
    for i, m in enumerate(masks):
        m[:244] = False
        m[295:] = False
        y, x = np.where(m)
        if len(x) >= 30:
            ans[i] = (float(np.median(x)), float(np.median(y)), len(x))
    return ans
