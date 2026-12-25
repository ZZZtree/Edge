"""Frozen transfer scenarios. Distances are relative to the initial marker."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    scene: int
    height: int
    route: tuple  # first, return, opposite, staging (mirrored on B)
    drops: tuple  # A, B
    planned: str
    cadence: str
    prompts: tuple
    expected: str

    def waypoints(self, decision):
        return [v * (1 if decision == "A" else -1) for v in self.route]

    def target(self, decision):
        return self.drops["AB".index(decision)]


CASES = [
    Case(
        "base",
        0,
        50,
        (28, 0, -28, 0),
        (28, -16),
        "A",
        "gap",
        (
            "从左侧开始检查。",
            "更改最终放置点，改放到右侧。",
            "物块已到达放置区，请放下并松开。",
        ),
        "ABA",
    ),
    Case(
        "reverse",
        1,
        60,
        (30, 6, -17, 4),
        (12, -22),
        "B",
        "steady",
        (
            "先去右边的检查位，再转到另一侧。",
            "右边已被占用，把最终落点换到左边。",
            "检查完毕，现在松手放下。",
        ),
        "BAA",
    ),
    Case(
        "slip",
        2,
        70,
        (22, -5, -28, 3),
        (20, -14),
        "A",
        "gap",
        (
            "第一个检查点选右侧。",
            "卸货地点换了，最终放在右边。",
            "到位后把物块放下并松开。",
        ),
        "BBA",
    ),
    Case(
        "jitter",
        1,
        65,
        (19, 9, -32, -6),
        (17, -25),
        "B",
        "jitter",
        (
            "右边稍后再查，先从左边检查。",
            "取消原来的右侧落点，最后放在左侧。",
            "已到终点，放下物体。",
        ),
        "AAA",
    ),
]


def schedule(cadence):
    steps = list(range(8, 2401, 8))
    if cadence == "gap":
        steps[:40] = [1 + 5 * i for i in range(16)] + [201 + 5 * i for i in range(24)]
    elif cadence == "jitter":
        # Deterministic release jitter with the same frame count. Keep
        # grip-feedback cadence fixed during [5,8] seconds.
        for i in range(len(steps) - 1):
            if i < 115 or i >= 205:
                steps[i] += (-3, 1, 2, -1, 0)[i % 5]
    elif cadence != "steady":
        raise ValueError(cadence)
    return steps
