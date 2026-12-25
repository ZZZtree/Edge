"""Fixed-camera RGB-D simulator. Geometry IDs are never passed to the detector."""

import cv2, numpy as np, mujoco as mj
from whole_v2 import Bench, T, rows, sizes
from time import perf_counter as now


class RGBBench(Bench):
    def __init__(self, i,scene_builder=None):
        super().__init__(i,scene_builder)
        for j in range(3):
            c = self.m.camera("view" + str(j))
            self.m.cam_orthographic[c.id] = 0
            c.fovy = (32 if j==0 else 65) if self.m.cam_bodyid[c.id] else 32
        self.seed = 0
        self.m.geom_rgba[self.mask] = [0.94, 0.08, 0.04, 1]

    def capture(self, d):
        if not self.rend:
            self.rend = mj.Renderer(self.m, height=300, width=400)
        rr = self.rend
        frames = []
        for j in range(3):
            rr.update_scene(d, camera="view" + str(j))
            rgb = rr.render()
            rr.enable_depth_rendering()
            z = rr.render()
            rr.disable_depth_rendering()
            c = d.camera("view" + str(j))
            frame = (rgb, z, c.xpos.copy(), c.xmat.copy().reshape(3, 3))
            cid = self.m.camera("view"+str(j)).id
            if self.m.cam_bodyid[cid]:
                frame += (float(self.m.cam_fovy[cid]),)
            frames.append(frame)
        return frames

    def observe(self, d):
        return detect(self.capture(d), self.seed)


def detect(frames, seed=0, x_limit=0.18, geometry=False):
    rng = np.random.default_rng(seed)
    cloud = []
    cnt = []
    ids = []
    for j,(rgb, z, pos, rot, *intr) in enumerate(frames):
        mask = frames.masks[j] if hasattr(frames,"masks") else cv2.inRange(
            cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV), (0, 154, 38), (5, 255, 255)
        )
        mask = cv2.erode(mask, np.ones((3, 3), np.uint8))
        _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        if len(stats) < 2 or max(stats[1:, 4]) < 65:
            cnt.append(0)
            continue
        mask = labels == 1 + stats[1:, 4].argmax()
        y, x = np.nonzero(mask & (z > (0.10 if intr else 0.35)) & (z < (1.8 if intr else 1.10)))
        cnt.append(len(x))
        if len(x) < 10:
            continue
        dep = z[y, x] + rng.normal(0, 0.0006, len(x))
        f = 150 / np.tan(np.deg2rad(intr[0]/2 if intr else 16))
        ids.append(j)
        cloud.append(
            np.c_[(x - 199.5) / f, (149.5 - y) / f, -np.ones(len(x))]
            * dep[:, None]
            @ rot.T
            + pos
        )
    if not cloud:
        return
    pts = np.vstack(cloud)
    pts = pts[
        (pts[:, 2] > T[2] + 0.001)
        & (pts[:, 2] < T[2] + 0.32)
        & (abs(pts[:, 0] - T[0]) < x_limit)
        & (abs(pts[:, 1] - T[1]) < 0.16)
    ]
    if len(pts) < 10:
        return
    lo, hi = np.percentile(pts, [2, 98], axis=0)
    center=(lo+hi)/2
    extra={}
    if getattr(frames,"policy","original")in ("priority","adaptive") and 2 in ids:
        from raw_pose import top_center
        center,extra['top_weight']=top_center(cloud,ids,center,x_limit,frames.policy=="adaptive")
    if geometry:
        planar = pts[:,:2]
        ridge=planar[pts[:,2]>hi[2]-.004]
        values, vec = np.linalg.eigh(np.cov((ridge if len(ridge)>20 else planar).T))
        length, width = (np.diff(np.percentile(planar @ vec,[2,98],axis=0),axis=0)[0]*1000)[::-1]
        yaw = np.degrees(np.arctan2(vec[1,1],vec[0,1]))%180 - 90
        height=(hi[2]-lo[2])*1000
        flat=bool(length>1.25*height and length>1.25*width)
        extra.update(yaw=float(yaw),flat=flat,width=float(np.median([width,height]) if flat else (width+length)/2),length=float(length))
    return dict(
        **extra,
        xyz=center.round(5).tolist(),
        size_mm=((hi - lo) * 1000).round(1).tolist(),
        pixels=cnt,
    )


if __name__ == "__main__":
    b = RGBBench(1)
    b.reset(rows[0])
    f = b.capture(b.d)
    print(b.origin, detect(f))
    cv2.imwrite("results/rgb3.jpg", np.hstack([r[0] for r in f])[:, :, ::-1])
    b.close()

