"""Durable goal DAG. Single coordinator, CAS revisions and explicit reconciliation."""

import json, sqlite3, time
from graphlib import TopologicalSorter
from contextlib import contextmanager
from pathlib import Path


class Journal:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.executescript(
            """
    PRAGMA journal_mode=WAL;
    PRAGMA synchronous=FULL;
    CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, rev INTEGER, doc TEXT);
    CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,job TEXT,rev INTEGER,at_ns INTEGER,kind TEXT,detail TEXT);
    """
        )

    def close(self):
        self.db.close()

    def load(self, key):
        r = self.db.execute("select rev,doc from jobs where id=?", (key,)).fetchone()
        return (r[0], json.loads(r[1])) if r else (0, None)

    @contextmanager
    def edit(self, key, rev, kind, detail=None):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            latest, d = self.load(key)
            if latest != rev:
                raise RuntimeError("stale revision")
            if d is None:
                d = {"nodes": {}, "world": None}
            yield d
            self.db.execute(
                "insert or replace into jobs values(?,?,?)",
                (key, rev + 1, json.dumps(d, allow_nan=False)),
            )
            self.db.execute(
                "insert into events(job,rev,at_ns,kind,detail) values(?,?,?,?,?)",
                (key, rev + 1, time.time_ns(), kind, json.dumps(detail)),
            )
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def plan(self, key, rev, spec):
        spec = json.loads(json.dumps(spec))
        deps = {k: v.get("deps", []) for k, v in spec.items()}
        if not spec or any(x not in spec for l in deps.values() for x in l):
            raise ValueError("missing dependency")
        order = list(TopologicalSorter(deps).static_order())
        with self.edit(key, rev, "plan", spec) as d:
            old = d["nodes"]
            if any(n["status"] in ("running", "uncertain") for n in old.values()):
                raise RuntimeError("stop and reconcile first")
            changed = set()
            new = {}
            for k in order:
                if old.get(k, {}).get("spec") != spec[k] or changed.intersection(
                    deps[k]
                ):
                    changed.add(k)
                    new[k] = dict(status="pending", attempts=0, spec=spec[k])
                else:
                    new[k] = old[k]
            d["nodes"] = new

    def ready(self, key):
        rev, d = self.load(key)
        nodes = d["nodes"]
        if any(n["status"] in ("running", "uncertain") for n in nodes.values()):
            return rev, []
        return rev, [
            k
            for k, n in nodes.items()
            if n["status"] == "pending"
            and all(nodes[p]["status"] == "done" for p in n["spec"].get("deps", []))
        ]

    def start(self, key, rev, k):
        if k not in self.ready(key)[1]:
            raise RuntimeError("not ready")
        with self.edit(key, rev, "start", k) as d:
            n = d["nodes"][k]
            n["status"] = "running"
            n["attempts"] += 1
        return rev + 1

    def finish(self, key, rev, k, verified, evidence, world=None):
        with self.edit(key, rev, "finish", [k, verified, evidence]) as d:
            n = d["nodes"][k]
            if n["status"] != "running":
                raise RuntimeError("not in flight")
            if verified and not evidence:
                raise ValueError("missing evidence")
            n.update(
                status=(
                    "done"
                    if verified
                    else ("uncertain" if verified is None else "failed")
                ),
                evidence=evidence,
            )
            if world is not None:
                d["world"] = world

    def reconcile(self, key, rev, observe):
        # Query the world outside the write transaction. Unknown effects block replay.
        _, d = self.load(key)
        facts = {
            k: observe(k, n) for k, n in d["nodes"].items() if n["status"] != "pending"
        }
        with self.edit(key, rev, "reconcile", facts) as doc:
            nodes = doc["nodes"]
            for k, n in nodes.items():
                if k not in facts:
                    continue
                fact = facts[k]
                if fact is True:
                    n["status"] = "done"
                elif fact is None:
                    n["status"] = "uncertain"
                elif n["attempts"] <= n["spec"].get("retries", 1):
                    n["status"] = "pending"
                else:
                    n["status"] = "failed"
                if (
                    any(nodes[x]["status"] != "done" for x in n["spec"].get("deps", []))
                    and n["status"] == "done"
                ):
                    n["status"] = "uncertain"

    def events(self, key):
        return list(
            self.db.execute(
                "select seq,rev,kind,detail from events where job=? order by seq",
                (key,),
            )
        )
