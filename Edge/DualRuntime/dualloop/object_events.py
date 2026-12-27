"""One world, one motion owner, one speculative observation. No background polling."""

import re
import time


def parse(text, catalog):
    """Restricted tabletop grammar: comma separates independent orders, 然后 adds a dependency."""
    seq, deps, after = [], {}, False
    for part in re.split(r"(然后|接着|再把|[，,；;。])", text):
        part = part.strip()
        if not part:
            continue
        if part in ("然后", "接着", "再把"):
            if not seq or after:
                raise ValueError("missing predecessor")
            after = True
            continue
        if part in "，,；;。":
            continue
        ids = [i for i, item in catalog.items() if item[0] in part]
        if len(ids) != 1 or ids[0] in deps:
            raise ValueError("one distinct named target per step")
        i = ids[0]
        tail = part.split(catalog[i][0], 1)[1]
        prefix = part.split(catalog[i][0], 1)[0]
        goals = {
            "盘": r"放(?:到|在)托盘上?",
            "盒": r"放(?:入|到|进)盒子里?",
            "持": r"抬升10厘米并保持",
        }
        matches = [g for g, pattern in goals.items() if re.fullmatch(pattern, tail)]
        if (
            not re.fullmatch("请?先?把?", prefix)
            or len(matches) != 1
            or (seq and seq[-1][1] == "持")
        ):
            raise ValueError("unsupported instruction")
        deps[i] = [seq[-1][0]] if after else []
        seq.append((i, matches[0]))
        after = False
    if not seq or after:
        raise ValueError("incomplete instruction")
    return seq, deps


class ObjectEvents:
    def __init__(self, spec, enabled, ttl=2.0):
        self.spec = spec
        self.enabled = enabled
        self.ttl = ttl
        self.cache = None
        self.events = []
        self.done = set()
        self.failed = set()
        self.links = {}
        self.subscriptions = set()
        self.generation = 0
        self.origin = time.monotonic()
        if enabled:
            self.log(
                "dependencies",
                reads={k: [v["target"], v["goal"]] for k, v in spec.items()},
            )

    def log(self, kind, **info):
        self.events.append(
            dict(
                ms=round((time.monotonic() - self.origin) * 1000, 3), kind=kind, **info
            )
        )

    def subscribe(self, i):
        g = self.spec[str(i)]["goal"]
        self.subscriptions = {i} | ({g} if g in ("盘", "盒") else set())
        self.log("subscribe", target=i, goal=g)

    def invalidate(self, reason):
        self.generation += 1
        self.cache = None
        self.subscriptions.clear()
        self.log("invalidate", reason=reason)

    def changed(self, item, hazard=False):
        """Owner-thread input for a scene delta. Unknown or spatial risks always win."""
        affected = {i for i, g in self.links.items() if item in (i, g)}
        for i in affected:
            del self.links[i]
        if hazard or item is None:
            self.links.clear()
        if hazard or item is None or item in self.subscriptions or affected:
            self.invalidate("scene_changed")
            return True
        return False

    def feedback(self, i, ok):
        self.log("finished", target=i, ok=ok)
        if not self.enabled:
            return
        self.invalidate("step_end")
        (self.done if ok else self.failed).add(str(i))
        g = self.spec[str(i)]["goal"]
        if ok:
            self.links[i] = g
            self.log(
                "verified",
                target=i,
                relation={"盘": "on_tray", "盒": "in_box", "持": "held"}[g],
            )
        for key, v in self.spec.items():
            if key in self.done or key in self.failed:
                continue
            needs = set(v.get("deps", []))
            if needs & self.failed:
                self.failed.add(key)
                self.log("blocked", target=v["target"])
            elif needs <= self.done:
                return v["target"]

    def observe(self, b, rev, detect, pre=False):
        i = b.i
        start = time.monotonic()
        key = (
            id(b),
            id(b.d),
            i,
            rev,
            self.generation,
            float(b.d.time),
            b.d.qpos.tobytes(),
            b.d.cam_xpos.tobytes(),
            b.d.cam_xmat.tobytes(),
            getattr(b, "rig_policy", "original"),
            b.seed,
        )
        if self.cache is not None:
            token, stamp, obs = self.cache
            self.cache = None
            if not pre and token == key and start - stamp <= self.ttl:
                self.log("hit", target=i, age_ms=round((start - stamp) * 1000, 3))
                return None, obs
            self.invalidate("expired_or_changed")
        if self.enabled and i not in self.subscriptions:
            self.subscribe(i)
        frames = b.capture(b.d)
        obs = detect(frames, b.seed, 0.255, True)
        self.log(
            "detect",
            target=i,
            pre=pre,
            cost_ms=round((time.monotonic() - start) * 1000, 3),
        )
        if pre and obs and obs["flat"]:
            self.cache = (key, start, obs)
        return frames, obs

    def after(self, c, result, b, detect):
        i = self.feedback(b.i, result["ok"])
        if (
            i is None
            or b.vision != "raw"
            or hasattr(b, "refine")
            or c.e.policy is not None
        ):
            return
        if c.rev != c.e.state.revision or c.e.closed:
            self.invalidate("cancelled")
            return
        old = b.i, b.initial_time
        try:
            b.i, b.initial_time = i, b.d.time
            self.observe(b, c.rev, detect, True)
            if c.rev != c.e.state.revision:
                self.invalidate("cancelled")
        except Exception:
            self.invalidate("prefetch_error")
            raise
        finally:
            b.i, b.initial_time = old
