from pantry import Camera, mj, np, SLOTS


class View(Camera):
    def render(self, index=0, *, out=None):
        c = mj.MjvCamera()
        mj.mjv_defaultCamera(c)
        x, y, z, d, az, el = [
            (0.38, 0, 0.017, 1.84, 180, -26),
            (0.56, self.r.d.qpos[0], -0.035, 1.12, 157, -29),
            (0.58, 0, -0.22, 1.53, 180, -90),
        ][index]
        c.lookat[:] = [x, y, z]
        c.distance = d
        c.azimuth = az
        c.elevation = el
        self.renderer.update_scene(self.r.d, camera=c, scene_option=self.opt)
        return (
            self.renderer.render(out=out) if out is not None else self.renderer.render()
        )


def scan(frame):
    """Fixed overview calibration. Only use unoccluded start/end frames."""
    items = []
    for x in [178, 326, 474, 622]:
        r, g, b = frame[346:368, x - 20 : x + 20].astype(np.float32).transpose(2, 0, 1)
        masks = [
            (r > g * 2.6) & (r > b * 3) & (r > 70),
            (r > g * 1.37) & (g > b * 3) & (g > 50),
            (g > r * 3) & (g > b * 1.13) & (g > 42),
        ]
        scores = np.mean(masks, axis=(1, 2))
        items.append(int(np.argmax(scores)) if max(scores) > 0.30 else None)
    if sorted(i for i in items if i is not None) != [0, 1, 2]:
        raise ValueError("无法确认三个包装盒和空位，停止搬运")
    return tuple(items)
