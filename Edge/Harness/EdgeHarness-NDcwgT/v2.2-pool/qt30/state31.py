"""Physical snapshot and exact predicates for the four-column simulator."""

import re
import numpy as np
from pantry import SLOTS, TOP
from stack import sense


def snapshot(s):
    contacts = tuple(len(s.r.touch(i)) for i in range(3))
    if s.held is None:
        if s.pose or any(contacts):
            raise ValueError("空手与接触冲突，请手动检查")
        return tuple(tuple(map(int, c)) for c in sense(s.r)), None
    if contacts[s.held] != 2 or not s.pose:
        raise ValueError("持物接触已丢失，禁止继续")
    cols = [[] for _ in SLOTS]
    for i in range(3):
        if i == s.held:
            continue
        x, y, z = s.r.xyz(i)
        j = int(np.argmin(np.abs(np.array(SLOTS) - y)))
        if (
            contacts[i]
            or np.hypot(x - 0.594, y - SLOTS[j]) >= 0.025
            or s.r.d.body(f"box{i}").xmat[8] < 0.9962
        ):
            raise ValueError("非目标物偏离工作位")
        cols[j].append((z, i))
    for c in cols:
        c.sort()
        for k, (z, i) in enumerate(c):
            if abs(z - TOP - 0.08 - 0.16 * k) > 0.006:
                raise ValueError("支撑高度异常")
    return tuple(tuple(i for z, i in c) for c in cols), s.held


def target(text, start):
    t = re.sub(r"[\s，。！、,！!]|请|把|将|色|方块|积木|块|的", "", text)
    c = "红蓝绿"
    m = re.fullmatch(
        r"([红蓝绿])(?:放|叠|移|堆|放置)(?:到|在|至)?([红蓝绿])上(?:面|方)?", t
    )
    if m and m[1] != m[2]:
        return ("on", c.index(m[1]), c.index(m[2]))
    m = re.fullmatch(
        r"([红蓝绿])(?:放|移|移动|放置)(?:到|在|至)?(?:第?([1234一二三四])列|空位)(其他留在原位)?",
        t,
    )
    if m:
        item = c.index(m[1])
        slots = (
            [int(m[2]) - 1 if m[2].isdigit() else "一二三四".index(m[2])]
            if m[2]
            else [i for i, v in enumerate(start[0]) if not v]
        )
        if not slots:
            raise ValueError("没有空位")
        return (
            "slot",
            item,
            slots,
            (
                tuple(tuple(i for i in col if i != item) for col in start[0])
                if m[3]
                else None
            ),
        )
    if t in ("平铺", "全部平铺", "拆垛", "重新平铺"):
        return ("flat",)
    if t in ("堆起来", "全部堆起来", "三个堆起来"):
        return ("stack",)
    m = re.fullmatch(r"(?:从下到上|自下而上|从下往上)(?:依次为|为)?([红蓝绿]{3})", t)
    if m and len(set(m[1])) == 3:
        return ("order", tuple(c.index(x) for x in m[1]))
    return None


def satisfied(goal, state):
    cols, held = state
    if not goal or held is not None:
        return False
    if goal[0] == "on":
        return any(col[-2:] == (goal[2], goal[1]) for col in cols)
    if goal[0] == "slot":
        _, item, slots, rest = goal
        return any(cols[j] and cols[j][-1] == item for j in slots) and (
            rest is None
            or tuple(tuple(i for i in col if i != item) for col in cols) == rest
        )
    if goal[0] == "flat":
        return max(map(len, cols)) == 1
    if goal[0] == "stack":
        return max(map(len, cols)) == 3
    return goal[1] in cols


def guard(state, op):
    cols, held = state
    j = int(op[-1]) - 1
    if op.startswith("pick_"):
        if held is not None or not cols[j]:
            raise ValueError("已持物或目标列为空，拦截抓取")
    elif op.startswith("put_"):
        if held is None or len(cols[j]) >= 3:
            raise ValueError("空手或目标列已满，拦截放置")
    else:
        raise ValueError("无法识别动作")
