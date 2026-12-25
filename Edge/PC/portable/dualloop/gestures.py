"""Trusted MuJoCo motion plugin. Never accepts device addresses."""

from .skills import Skill


def register(r):
    for token, name, count, kind in [
        ("关", "joint", 7, "arm"),
        ("姿", "pose", 7, "arm"),
        ("指", "finger", 20, "hand"),
        ("腕", "wrist", 1, "arm"),
    ]:

        def handler(node, name=name, count=count):
            if len(node.target) != count:
                raise ValueError("wrong target dimension")
            return name, node.target

        r.register(
            Skill(token, name, name, ("free",), "free", ("{side}:" + kind,)), handler
        )
    for token, name, angles in [
        ("开", "open_hand", (0, 0, 0, 0, 0)),
        ("合", "close_hand", (12, 15, 15, 15, 15)),
        ("点", "point", (10, 0, 12, 12, 12)),
    ]:

        def gesture(node, angles=angles):
            from math import radians

            if node.target:
                raise ValueError("gesture takes no arguments")
            return "finger", tuple(radians(v) for a in angles for v in (0, a, a, a))

        r.register(
            Skill(token, name, name, ("free",), "free", ("{side}:hand",)), gesture
        )
