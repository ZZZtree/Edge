"""Capability descriptors and DAG validation. Only trusted local plugins are loaded."""

from dataclasses import dataclass, replace, asdict
from graphlib import TopologicalSorter, CycleError
from importlib import import_module
from math import isfinite


@dataclass(frozen=True)
class Skill:
    token: str
    name: str
    label: str
    before: tuple
    after: str
    resources: tuple = ("r:arm", "r:hand", "object")
    version: int = 1


@dataclass(frozen=True)
class Node:
    id: str
    token: str
    deps: tuple = ()
    side: str = "r"
    target: tuple = ()
    extra: tuple = ()


class Registry:
    def __init__(self):
        self.entries = {}
        self.handlers = {}
        self.sealed = False

    def register(self, desc, handler=None):
        if (
            self.sealed
            or len(desc.token) != 1
            or not desc.resources
            or desc.token in self.entries
            or any(d.name == desc.name for d in self.entries.values())
        ):
            raise ValueError("invalid or duplicate skill")
        self.entries[desc.token] = desc
        if handler:
            self.handlers[desc.token] = handler

    def load(self, module):
        if self.sealed:
            raise ValueError("registry sealed")
        import_module(module).register(self)

    def describe(self):
        return [asdict(d) for d in self.entries.values()]

    def graph(self, nodes):
        ids = {n.id: n.deps for n in nodes}
        if (
            not nodes
            or len(ids) != len(nodes)
            or any(
                not n.id
                or n.id in n.deps
                or n.side not in ("r", "l")
                or n.token not in self.entries
                or not set(n.deps) <= ids.keys()
                or not all(map(isfinite, n.target))
                for n in nodes
            )
        ):
            raise ValueError("invalid node, dependency or target")
        try:
            order = tuple(TopologicalSorter(ids).static_order())
        except CycleError as e:
            raise ValueError("dependency cycle") from e
        by_id = {n.id: n for n in nodes}
        return tuple(by_id[i] for i in order)

    def compile(self, code, goal):
        if code in ("停", "缺"):
            raise ValueError("cancelled" if code == "停" else "unsupported")
        state = "seen"
        nodes = []
        for token in code:
            d = self.entries.get(token)
            if d is None or token in self.handlers or state not in d.before:
                raise ValueError("precondition failed at " + token)
            nodes.append(Node(d.name, token, (nodes[-1].id,) if nodes else ()))
            state = d.after
        if (
            state != "done"
            or goal != nodes[-1].token
            or ("右" in code) != (goal == "右")
        ):
            raise ValueError("goal mismatch")
        return self.graph(nodes)

    def prompt(self, text, width):
        desc = "，".join(
            k + "=" + v.label for k, v in self.entries.items() if k not in self.handlers
        )
        return dict(
            system="你控制右臂，按动作发生顺序输出汉字，每个原子技能一个字。可用技能："
            + desc
            + "。抓取需要靠近并下降，选择握或捏其中一个闭合再抬升。仅上提以持结束，右移以右结束，入盒以盒结束，上盘以盘结束，立放以立结束。宽度不超过25毫米用捏，更粗用握。上提和右移默认各10厘米。取消回复停，不支持回复缺。只输出技能字。",
            text=f"横放目标，宽{width}毫米。{text}",
            grammar='root ::= [观停缺] | "近降" [握捏] "升" [持右盒盘立]',
        )


def registry(plugins=()):
    r = Registry()
    for t, n, label, b, a in [
        ("近", "approach", "张开靠近", "seen", "near"),
        ("降", "descend", "下降", "near", "aligned"),
        ("捏", "pinch", "两指捏", "aligned", "closed"),
        ("握", "grasp", "侧握", "aligned", "closed"),
        ("升", "lift", "提升10厘米", "closed", "lifted"),
        ("持", "hold", "保持", "lifted", "done"),
        ("右", "carry", "右移10厘米并保持", "lifted", "done"),
        ("盒", "bin", "放入盒子", "lifted", "done"),
        ("盘", "tray", "置于托盘", "lifted", "done"),
        ("立", "upright", "立放到托盘", "lifted", "done"),
    ]:
        r.register(Skill(t, n, label, (b,), a))
    r.register(Skill("观", "observe", "仅观察", ("seen",), "done", ("camera",)))
    r.load("dualloop.gestures")
    for module in plugins:
        r.load(module)
    r.sealed = True
    return r
