"""Opt-in simulator adapter. No driver or hardware control."""

from .adaptive3d import Region, Direction, detect, servo, torch, np
from pathlib import Path


class Interaction3D:
    def __init__(self, learned_direction=False, rotation=None, *, fast_rgb=False):
        self.fast_rgb = fast_rgb
        self.rotation = rotation
        self.region = Region()
        self.direction = Direction() if learned_direction else None
        for model in (self.region, self.direction):
            if model is None:
                continue
            model.load_state_dict(
                torch.load(
                    Path(__file__).parent / "v2" / (type(model).__name__ + ".pt"),
                    map_location="cpu",
                    weights_only=True,
                )
            )
            model.eval()

    def select(self, frames, action):
        if action not in ("pull", "press"):
            raise ValueError("unsupported action")
        if len(frames) != 3 or any(
            x.dtype != np.uint8 or x.shape != (288, 384, 3) for x in frames
        ):
            raise ValueError("three calibrated RGB views required")
        items = detect(frames, self.rotation, fast=self.fast_rgb)
        if not items:
            return dict(status="REOBSERVE")
        j = self.region.choose(items, int(action == "press"))
        return dict(
            status="candidate", action=action, index=j, xyz_m=items[j][0].tolist()
        )

    def simulate_pull(self, scene):
        proposal = self.select(scene.rgb(), "pull")
        if proposal["status"] != "candidate":
            return proposal
        p = np.array(proposal["xyz_m"])
        if not scene.latch(p):
            return dict(status="miss")
        status, peak, steps = servo(
            p, proposal["index"], scene.rgb, scene.drive, self.direction, self.rotation,
            fast=self.fast_rgb
        )
        # Fixture state is read only to score this simulation.
        if scene.i != 0:
            status = "wrong_part"
        elif status == "ok" and scene.progress() < 0.20:
            status = "short"
        return dict(status=status, peak_m=peak, steps=steps)
