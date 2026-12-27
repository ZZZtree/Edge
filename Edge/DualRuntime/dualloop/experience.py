"""Versioned episodes for simulation only. Never infer success from a preview."""

import json, sqlite3, time, math, statistics
from contextlib import closing


def signature(o, hand, goal):
    return [hand, goal, float(o["width"]), float(o["length"]), float(o["yaw"])]


def distance(a, b):
    if a[:2] != b[:2]:
        return math.inf
    return math.dist(
        [x / s for x, s in zip(a[2:], (8, 20, 20))],
        [x / s for x, s in zip(b[2:], (8, 20, 20))],
    )


def candidate(x):
    v, e = x
    return tuple(map(float, v)), bool(e)


class Memory:
    def __init__(self, path, scope):
        self.path = path
        self.scope = scope
        with closing(sqlite3.connect(path)) as db:
            db.executescript(
                """
        pragma journal_mode=WAL;
        create table if not exists episodes(id integer primary key,scope text,context text,params text,reason text,ms real,verified integer);
        create index if not exists episode_scope on episodes(scope,id);
        create table if not exists versions(id integer primary key,scope text,cutoff integer,parent integer,decision text,metrics text);
        create table if not exists heads(scope text primary key,version integer);
        """
            )

    def add(self, ctx, x, reason, ms, verified=False):
        if verified and reason != "ok":
            raise ValueError("contradictory outcome")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "insert into episodes values(NULL,?,?,?,?,?,?)",
                (
                    self.scope,
                    json.dumps(ctx),
                    json.dumps(candidate(x)),
                    reason,
                    ms,
                    int(verified),
                ),
            )

    def head(self, db):
        return db.execute(
            "select version from heads where scope=?", (self.scope,)
        ).fetchone() or (0,)

    def freeze(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("begin immediate")
            top = db.execute(
                "select coalesce(max(id),0) from episodes where scope=?", (self.scope,)
            ).fetchone()[0]
            return db.execute(
                "insert into versions values(NULL,?,?,?,'trial','{}')",
                (self.scope, top, self.head(db)[0]),
            ).lastrowid

    def evaluate(self, version, base, trial, monitor=False):
        # Paired validation on the same scenario IDs. Any success/safety regression vetoes promotion.
        if len(base) < 2 or set(base) != set(trial):
            raise ValueError("unpaired validation")
        safe = all(
            not trial[k].get("unsafe")
            and not trial[k].get("timeout")
            and trial[k]["ok"] >= r["ok"]
            for k, r in base.items()
        )
        cost = lambda rows: sum(r["attempts"] for r in rows.values())
        improved = cost(trial) < cost(base) or sum(
            r["ok"] for r in trial.values()
        ) > sum(r["ok"] for r in base.values())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("begin immediate")
            parent, status = db.execute(
                "select parent,decision from versions where scope=? and id=?",
                (self.scope, version),
            ).fetchone()
            current = self.head(db)[0]
            if monitor:
                if version != current or status != "promote":
                    raise ValueError("not active")
                if safe and cost(trial) <= cost(base):
                    return "keep"
                choice = "rollback"
            else:
                if status != "trial" or parent != current:
                    raise ValueError("stale trial")
                choice = (
                    "promote"
                    if safe and improved and cost(trial) <= cost(base)
                    else "reject"
                )
            db.execute(
                "update versions set decision=?,metrics=? where id=?",
                (choice, json.dumps([base, trial]), version),
            )
            if choice != "reject":
                db.execute(
                    "insert or replace into heads values(?,?)",
                    (self.scope, version if choice == "promote" else parent),
                )
            return choice

    def neighbors(self, ctx, version=None):
        with closing(sqlite3.connect(self.path)) as db:
            if version is None:
                version = self.head(db)[0]
            if not version:
                return []
            limit = db.execute(
                "select cutoff from versions where scope=? and id=?",
                (self.scope, version),
            ).fetchone()[0]
            rows = db.execute(
                "select context,params,reason,ms,verified from episodes where scope=? and id<=? order by id desc limit 1024",
                (self.scope, limit),
            )
            out = []
            for c, x, r, ms, ok in rows:
                d = distance(ctx, json.loads(c))
                if d <= 2:
                    out.append((d, candidate(json.loads(x)), r, ms, ok))
            return sorted(out, key=lambda a: a[0])[:64]

    def rank(self, ctx, items, version=None):
        prior = self.neighbors(ctx, version)

        def score(x):
            v, e = candidate(x)
            total = 0
            for d, (w, f), r, ms, ok in prior:
                if e != f:
                    continue
                gap = sum(
                    ((a - b) / s) ** 2 for a, b, s in zip(v, w, (10, 10, 10, 15, 6, 6))
                )
                total += (2 if ok else (-1 if r != "ok" else 0)) * math.exp(-gap - d)
            return total

        times = sorted(r[3] for r in prior if r[3] > 0)
        p95 = times[math.ceil(0.95 * len(times)) - 1] if len(times) >= 3 else None
        return sorted(items, key=score, reverse=True), p95
