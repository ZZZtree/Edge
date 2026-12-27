"""Optional two-model path. Only immutable weights cross the worker boundary."""

from pathlib import Path
from contextlib import contextmanager
from hashlib import sha256
from ..tiers import Pool, clock
from ..forecast import StageForecaster, ForecastConfig
from .adaptive3d import Region, Direction, torch, np, detect, servo


class Scheduled:
    def __init__(self, mode=0, fast=False, budget=32768):
        self.pool = Pool(budget)
        self.fast = fast
        self.mode = mode
        self.pred = StageForecaster(
            ForecastConfig(
                warmup_samples=3, guard_ns=1000000, fixed_offsets_ns={"servo": 0}
            )
        )
        self.assets = {}
        for cls in (Region, Direction):
            path = Path(__file__).parent / "v2" / (cls.__name__ + ".pt")
            digest = sha256(path.read_bytes()).digest()
            size = sum(t.numel() * t.element_size() for t in cls().parameters())

            def load(cls=cls, path=path, digest=digest):
                import io

                payload = path.read_bytes()
                if sha256(payload).digest() != digest:
                    raise ValueError("model changed")
                model = cls()
                model.load_state_dict(
                    torch.load(
                        io.BytesIO(payload), map_location="cpu", weights_only=True
                    )
                )
                return model.eval()

            self.assets[cls] = ((cls.__name__, digest), size, load)

    @contextmanager
    def use(self, ctx, cls):
        t = clock()
        with self.pool.lease(ctx, *self.assets[cls]) as model:
            self.wait += clock() - t
            yield model

    def run(self, scene, ctx):
        self.wait = 0
        self.pool.bind(ctx, [self.assets[Direction][0]])
        try:
            start = clock()
            plan = self.pred.predict(
                "select", "servo", phase_started_ns=start, now_ns=start, mode=self.mode
            )
            self.reason = plan.reason
            with self.use(ctx, Region) as region:
                if plan.should_prepare:
                    self.pool.reserve(ctx, *self.assets[Direction], at=plan.start_at_ns)
                items = detect(scene.rgb(), fast=self.fast)
                if not items:
                    return "REOBSERVE"
                j = region.choose(items, 0)
                p = np.array(items[j][0])
            if not scene.latch(p):
                return "miss"
            self.pred.observe_stage("select", clock() - start)
            with self.use(ctx, Direction) as net:
                self.pred.observe_queue(0, stage="servo")
                self.pred.observe_setup(
                    self.pool.entries[self.assets[Direction][0]].cost, stage="servo"
                )
                status, _, _ = servo(p, j, scene.rgb, scene.drive, net, fast=self.fast)
            if scene.i != 0:
                return "wrong_part"
            if status == "ok" and scene.progress() < 0.20:
                return "short"
            return status
        finally:
            self.pool.cancel()
