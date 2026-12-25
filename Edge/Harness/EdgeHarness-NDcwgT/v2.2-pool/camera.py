from marvin import *


class Camera:
    def __init__(self, r):
        self.r = r
        self.renderer = mj.Renderer(r.m, height=540, width=800)
        self.opt = mj.MjvOption()
        self.opt.sitegroup[:] = 0
        self.opt.geomgroup[3:] = 0

    def render(self, index=0, *, out=None):
        if index < 2:
            cam = mj.MjvCamera()
            mj.mjv_defaultCamera(cam)
            cam.lookat[:] = [0.30, 0, -0.12] if not index else [0.56, 0, -0.09]
            cam.distance = 1.56 if not index else 0.81
            cam.azimuth = 151 if not index else 177
            cam.elevation = -18 if not index else -32
        else:
            cam = index - 2
        ren = self.renderer
        ren.update_scene(self.r.d, camera=cam, scene_option=self.opt)
        if index == 5:
            ren.enable_depth_rendering()
            depth = ren.render()
            ren.disable_depth_rendering()
            return np.repeat(
                (255 * np.clip(1 - depth / 2, 0, 1)).astype("uint8")[:, :, None],
                3,
                axis=2,
            )
        return ren.render(out=out) if out is not None else ren.render()

    def close(self):
        self.renderer.close()


if __name__ == "__main__":
    from PIL import Image

    r = Robot()
    c = Camera(r)
    Image.fromarray(c.render()).save("check.png")
    c.close()
