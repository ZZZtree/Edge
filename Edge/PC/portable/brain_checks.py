from brain_execute import *
import tempfile, collections


class Sync:
    def __init__(self):
        self.q = [collections.deque(maxlen=4) for _ in range(3)]

    def offer(self, cam, stamp, frame):
        q = self.q[cam]
        if q and stamp <= q[-1][0]:
            return False
        q.append((stamp, frame))
        return True

    def pull(self, t):
        if not all(self.q):
            return
        frames = [q[-1] for q in self.q]
        stamps = [x[0] for x in frames]
        if (
            t - min(stamps) > 0.060
            or max(stamps) > t
            or max(stamps) - min(stamps) > 0.012
        ):
            return
        for q in self.q:
            q.clear()
        return [v for _, v in frames]


def calib(frames):
    # Two-height calibration fixture; synthetic corner observations with 0.25 px independent noise.
    f = 150 / np.tan(np.deg2rad(16))
    K = np.array([[f, 0, 199.5], [0, f, 149.5], [0, 0, 1]])
    board = T + np.array(
        [
            [x, y, z]
            for x in np.linspace(-0.12, 0.12, 6)
            for y in np.linspace(-0.12, 0.12, 5)
            for z in [0.02, 0.15]
        ]
    )
    flip = np.diag([1, -1, -1])
    rng = np.random.default_rng(339)
    out = []
    err = []
    for im, d, p, R in frames:
        rot = flip @ R.T
        uv = cv2.projectPoints(board, cv2.Rodrigues(rot)[0], -rot @ p, K, None)[0]
        ok, r, t = cv2.solvePnP(board, uv + rng.normal(0, 0.25, uv.shape), K, None)
        assert ok
        C = cv2.Rodrigues(r)[0].T
        pos = -C @ t.ravel()
        err.append(float(np.linalg.norm(pos - p) * 1000))
        out.append((im, d, pos, C @ flip))
    return out, err


def checks():
    stats = {}
    m = Memory(OUT / "experience.db")
    assert m.db.execute("select count(*) from episode").fetchone()[0] == 60
    assert not m.db.execute(
        'select 1 from policy where enabled=1 and choice not in ("A","B")'
    ).fetchall()
    obs = read("filtered")[0]["obs"]
    m.activate(0)
    assert not m.recall(obs)
    m.activate(2)
    assert m.recall(obs) == "B"
    old = m.change("pending")
    m.change("cancel")
    assert not m.fresh(old)
    assert m.see(obs, 0) == m.see(None, 0.2) and m.see(None, 0.26) == None
    assert not route(m, "PLXAH", obs, "X") and not route(m, "PDALXH", obs, "")
    voice = json.loads((OUT / "asr.json").read_text())
    stats["voice"] = [(t, handle_voice(m, t)) for t in voice]
    assert stats["voice"][0][1] == "cancel_pending"
    b = RGBBench(1)
    try:
        case = next(r for r in read("filtered") if r["n"] == 6 and r["i"] == 1)
        b.reset(case)
        b.seed = 601
        sync = Sync()
        f = b.capture(b.d)
        for j, v in enumerate(f):
            sync.offer(j, j * 0.015, v)
        assert not sync.pull(0.035)
        for j, v in enumerate(f):
            sync.offer(j, 0.05 + j * 0.003, v)
        packet = sync.pull(0.059)
        assert packet and not sync.pull(0.06)
        frames, errors = calib(packet)
        stats.update(
            calib_mm=errors,
            object_mm=float(1000 * np.linalg.norm(b.origin - detect(frames)["xyz"])),
        )
        for j in range(3):
            no_target = [(np.zeros_like(x), z, p, R) for x, z, p, R in frames]
            assert not detect(no_target)
        result = execute(m, b, case, "近降握升右持", interrupt=voice[0])
        assert (
            result["cancelled"]
            and not result["committed"]
            and result["attempts"][0]["accept"]
        )
        stats["pause"] = result
        raw = next(
            x["raw"]
            for x in read("plans")
            if x["goal"] == "" and match(decode(x["raw"]), "")
        )
        stats["lift"] = execute(m, b, case, raw, goal="")
        assert stats["lift"]["result"]["audit_ok"]
    finally:
        b.close()
    (OUT / "checks.json").write_text(json.dumps(stats))
    print(stats["voice"], errors, stats["object_mm"])


if __name__ == "__main__":
    checks()
