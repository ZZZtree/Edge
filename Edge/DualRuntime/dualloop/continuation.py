"""Resume a simulated placement without re-grasping."""

from .branches import snapshot, restore


def save_world(b):
    return dict(
        physics=snapshot(b),
        grip={k: getattr(b, k).tolist() for k in ("pre", "end") if hasattr(b, k)},
    )


def load_world(b, state):
    import numpy as np

    if isinstance(state, dict):
        for k, values in state["grip"].items():
            setattr(b, k, np.array(values))
        state = state["physics"]
    # Avoid recomputing solver warm-start when the new scene is already identical.
    if snapshot(b) != state:
        restore(b, state)


def place(b, c, step, destination, held, facts, width, prior=()):
    from .table import transfer, verify, np, score
    from .settling import confirm

    placed = verify(b, b.d, b.i, destination) == "ok" and not facts["contact"]
    if step != "place":
        return dict(
            ok=placed if step == "verify" else held or placed,
            stage="placed" if placed else ("held" if held else "lost"),
            facts=facts,
        )
    if not held:
        return dict(ok=False, stage="lost", facts=facts)
    before = b.d.xpos[b.other].copy()
    reasons = []

    def monitor(stage, d):
        c.check()
        if stage != c.e.state.phase:
            c.phase(stage)
        if b.other and np.max(np.linalg.norm(d.xpos[b.other] - before, axis=1)) > 0.005:
            raise ValueError("neighbor_displaced")

    values = [75, 62, 55, 68] if width <= 25 else [20, 40, 12, 28]
    tried = {v["release"] for v in prior if isinstance(v, dict)}
    for release in [v for v in values if v not in tried][:2]:
        report = {}
        try:
            reason, d = transfer(b, destination, 0, monitor, release)
            monitor("verify", d)
            first = reason
            reason = confirm(b, d, destination, reason, c, monitor, report, verify, score)
        except ValueError as exc:
            if str(exc) != "neighbor_displaced":
                raise
            first = reason = str(exc)
        reasons.append(dict(release=release, initial=first, result=reason, settlement=report))
        if reason == "ok":
            c.check()
            b.d = d
            return dict(ok=True, stage="placed", facts=reasons)
    return dict(ok=False, stage="transfer_failed", facts=reasons)
