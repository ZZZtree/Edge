"""Repeatable physics tests. Failure of a manipulation is recorded as data."""

import json, sys
from adaptive import TableRobot, Lift, CASES, locate, np
from camera import Camera


def test(scene=None):
    r = TableRobot()
    cam = Camera(r)
    results = []
    try:
        try:
            locate(np.zeros((540, 800, 3), dtype=np.uint8))
        except ValueError:
            pass
        else:
            raise AssertionError("empty camera image accepted")
        for i, case in enumerate(CASES):
            if scene is not None and i != scene:
                continue
            r.scene_id = i
            for h, t, closed in [
                (case[4], case[5], False),
                (case[4], case[5], True),
                (65, 1750, True),
            ]:
                a = Lift(r, cam, dict(action="cycle", height_mm=h, hold_ms=t))
                while not a.tick():
                    if closed and a.i % 8 == 0 and 1000 <= a.i <= a.hold_end:
                        a.feedback(cam.render(0))
                d = a.result()
                assert abs(d["initial_y_mm"] - d["observed_y_mm"]) < 2
                assert abs(d["contact_mu_min"] - case[2]) < 0.001
                assert closed == bool(d["feedback_frames"])
                if closed:
                    assert d["success"], d
                if closed and i == 1:
                    assert d["hold_max_error_mm"] < 15
                results.append(d)
                print(json.dumps(d), flush=True)
    finally:
        cam.close()
    return results


if __name__ == "__main__":
    test(int(sys.argv[1]) if len(sys.argv) > 1 else None)
