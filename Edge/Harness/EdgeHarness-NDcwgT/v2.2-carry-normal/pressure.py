"""Three repeatable carry tests. Commanded offsets follow a timed path in simulation time."""

from adaptive import Lift, CASES, solve_path, marker, np
import time

# (name, relative lateral waypoint in mm, time in hold ticks, force pulses)
ROUTES = [
    ("往返换向", [(0, 0), (40, 0), (265, 28), (530, -28), (600, -28)], []),
    ("低摩擦横移", [(0, 0), (65, 0), (470, -44), (600, -44)], [(235, 275, 2.0)]),
    (
        "低摩擦二次变向",
        [(0, 0), (35, 0), (210, 46), (365, 12), (555, 52), (600, 52)],
        [(190, 220, 3.0), (365, 405, -3.0)],
    ),
]


def trial(scene):
    title, path, pulses = ROUTES[scene]
    action = dict(
        action="cycle",
        height_mm=CASES[scene][4],
        hold_ms=3000,
        waypoints=path,
        pulses=pulses,
    )
    desc = " → ".join(f"{int(v):+d}" for t, v in path[1:-1])
    return (
        scene,
        f'{title}   /   抬高 {action["height_mm"]} mm   /   横移 {desc} mm',
        action,
    )


class Carry(Lift):
    def __init__(self, r, camera, plan):
        super().__init__(r, camera, plan)
        self.route = plan["waypoints"]
        self.pulses = plan["pulses"]
        self.start_y = CASES[r.scene_id][1]
        self.delta = 0.0
        self.yerr = []
        self.force_ticks = 0
        start = time.monotonic()
        self.paths = {0: (r.path, self.extra)}
        for _, mm in self.route:
            if mm in self.paths:
                continue
            y = self.shift + mm / 1000
            p = solve_path(r, y, self.h / 1000)
            self.paths[mm] = (p, solve_path(r, y, (self.h + self.cap) / 1000) - p)
        self.solve_ms += round(1000 * (time.monotonic() - start), 2)
        self.origin = None

    def tick(self):
        tick = self.i + 1 - 1000
        if 0 <= tick <= 600:
            for (a, x), (b, y) in zip(self.route, self.route[1:]):
                if tick <= b:
                    break
            u = (tick - a) / (b - a)
            u = u * u * (3 - 2 * u)
            self.delta = x + (y - x) * u
            start, end = self.paths[x], self.paths[y]
            self.r.path = start[0] + (end[0] - start[0]) * u
            self.extra = start[1] + (end[1] - start[1]) * u
        pulse = sum(f for a, b, f in self.pulses if a <= tick < b)
        self.r.d.body("payload").xfrc_applied[0] = pulse
        self.force_ticks += int(pulse != 0)
        done = super().tick()
        if 0 <= tick <= 600:
            self.stage = "横移" if not pulse else "外力扰动"
            self.yerr.append(
                abs(1000 * self.r.d.body("payload").xpos[1] - self.start_y - self.delta)
            )
        return done

    def feedback(self, image):
        # Shift the marker reference to compensate for camera perspective.
        if self.origin is not None:
            self.ref = self.origin - 0.30 * self.delta
        super().feedback(image)
        if self.origin is None and self.ref is not None:
            self.origin = self.ref + 0.30 * self.delta

    def result(self):
        r = self.r
        d = super().result()
        target = self.start_y + self.route[-1][1]
        landing = float(
            np.linalg.norm(1000 * r.d.body("payload").xpos[:2] - [594, target])
        )
        ok = (
            self.bilateral
            and max(abs(np.array(self.hold) - self.h)) <= 15
            and max(self.yerr) < 20
            and landing < 25
            and abs(r.height()) < 0.005
            and not r.contacts()
        )
        d.update(
            success=bool(ok),
            target_y_mm=target,
            release_offset_mm=round(landing, 2),
            max_tracking_error_mm=round(float(max(self.yerr)), 2),
            force_ticks=self.force_ticks,
            final_z_error_mm=round(abs(r.height() * 1000), 3),
            released=not bool(r.contacts()),
        )
        return d


if __name__ == "__main__":
    from adaptive import TableRobot
    from camera import Camera

    r = TableRobot()
    c = Camera(r)
    try:
        for i in range(3):
            r.scene_id = i
            a = Carry(r, c, trial(i)[2])
            while not a.tick():
                if a.i % 8 == 0 and 1000 <= a.i <= 1600:
                    a.feedback(c.render())
            print(a.result(), flush=True)
    finally:
        c.close()
