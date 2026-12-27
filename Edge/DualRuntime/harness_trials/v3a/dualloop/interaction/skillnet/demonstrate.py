"""Offline fixture teacher. Joint geometry is privileged and never fed to the networks."""

from .episodes import *


def collect_demo(root, n):
    model = Interaction3D(fast_rgb=True)
    s = Scene()
    try:
        with (root / "demo.jsonl").open("x") as f:
            for j in range(n):
                seed = 220000 + j
                case = "stress" if j // 3 % 4 == 0 else "train"
                setup(s, seed, case)
                out = probe(s, model)
                row = dict(seed=seed, case=case, schema=1, task="pull")
                if isinstance(out, str):
                    row.update(status=out)
                else:
                    pts, cmd = out
                    axis = s.m.jnt_axis[1]
                    teacher_axis = [0, -axis[2], axis[1]] if s.kind else [0, -1, 0]
                    ks = s.sign / s.radius
                    directions = arc(ks, teacher_axis)
                    peak = 0
                    status = "ok"
                    for t in range(2, 8):
                        end = cmd[-1] + D * directions[t]
                        peak = max(peak, s.drive(np.linspace(cmd[-1], end, 73)))
                        cmd.append(end)
                        if peak > 0.033:
                            status = "tracking"
                            break
                        if t < 7 and not observe(s, end, pts):
                            status = "vision"
                            break
                    if status == "ok":
                        status = score(s, peak)
                    row.update(
                        status=status,
                        obs=np.asarray(pts).tolist(),
                        cmd=np.asarray(cmd).tolist(),
                        peak=float(peak),
                    )
                f.write(json.dumps(row) + "\n")
                if j % 50 == 0:
                    f.flush()
                    print(j, flush=True)
    finally:
        s.r.close()


if __name__ == "__main__":
    collect_demo(Path(sys.argv[1]), int(sys.argv[2]))
