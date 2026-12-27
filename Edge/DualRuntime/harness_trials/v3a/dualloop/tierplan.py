"""Cache only verified symbolic proposals; never cache execution permission."""

from .dispatch import literal
from .tiers import clock
from collections import OrderedDict


class PlanRoute:
    def __init__(self, brain, reg, version, limit=32, ttl_ns=30000000000):
        self.brain, self.reg, self.version = brain, reg, version
        self.limit, self.ttl = limit, ttl_ns
        self.memo = OrderedDict()

    def propose(self, ctx, text, width, check, mode="reuse", repair=False):
        check()
        q = self.reg.prompt(text, width)
        key = (ctx, self.version, tuple(sorted(q.items())))
        if not repair and mode != "model":
            code = literal(text, width)
            if code:
                check()
                return "rule", code, None
            if mode == "reuse" and key in self.memo:
                until, code = self.memo.pop(key)
                if clock() < until:
                    self.memo[key] = (until, code)
                    check()
                    return "memo", code, None
        code = self.brain(q)
        check()
        return "model", code, key if mode == "reuse" and not repair else None

    def confirm(self, key, code, goal, check):
        nodes = self.reg.compile(code, goal)
        check()
        if key is not None:
            self.memo[key] = (clock() + self.ttl, code)
            while len(self.memo) > self.limit:
                self.memo.popitem(last=False)
        return nodes
