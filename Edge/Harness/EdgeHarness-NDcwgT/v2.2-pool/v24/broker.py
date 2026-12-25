import json, threading, time, socketserver, sqlite3, os
from collections import deque
from pathlib import Path
from goals import plan, parse, apply, goal

now = time.monotonic


class Broker:
    def __init__(self, root, state, depth=3):
        self.root = root
        self.cv = threading.Condition()
        self.q = []
        self.done = deque(maxlen=16)
        self.state = state
        if not 0 <= depth <= 8:
            raise ValueError("AHEAD must be 0..8")
        self.depth = self.limit = depth
        self.dirty = False
        self.version = 0
        self.seq = 0
        self.busy = None
        self.paused = self.stop = False
        self.db = sqlite3.connect(
            root.parent / "episodes.sqlite", check_same_thread=False
        )
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS events(session TEXT,task INTEGER,ts REAL,kind TEXT,detail TEXT)"
        )
        self.db.execute("CREATE INDEX IF NOT EXISTS by_task ON events(session,task)")
        self.event(0, "start", state=state)
        self.worker = threading.Thread(target=self.prefetch, daemon=True)
        self.worker.start()

    def close(self):
        with self.cv:
            self.stop = True
            self.cv.notify_all()
        self.worker.join()
        self.db.close()

    def changed(self):
        self.dirty = True
        self.cv.notify_all()

    def prefetch(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.stop or self.dirty)
                if self.stop:
                    return
                self.dirty = False
                self.prepare()

    def event(self, i, kind, **data):
        with self.db:
            self.db.execute(
                "INSERT INTO events VALUES(?,?,?,?,?)",
                (
                    self.root.name,
                    i,
                    time.time(),
                    kind,
                    json.dumps(data, ensure_ascii=False),
                ),
            )

    def finish(self, t, status):
        self.q.remove(t)
        row = dict(
            id=t["id"],
            text=t["text"],
            status=status,
            ms=round(1000 * (now() - t["at"]), 2),
        )
        self.done.append(row)
        self.event(t["id"], status, summary=row, state=self.state)

    def prepare(self):
        # During execution, forecast the committed segment only once.
        s = self.busy["next"] if self.busy else self.state
        for j, t in enumerate(self.q):
            if t.get("cancel"):
                continue
            if j >= (self.depth):
                t.pop("cached", None)
                continue
            if t.get("cached") and t["cached"][0] == s:
                s = t["cached"][2]
                continue
            begin = now()
            base = s
            try:
                path, _ = plan(s, t["target"])
            except ValueError:
                t.pop("cached", None)
                break
            for _, a, b in path:
                s = apply(s, a, b)
            t["cached"] = (base, path, s, bool(self.busy))
            self.event(
                t["id"],
                "planned",
                version=self.version,
                base=base,
                path=path,
                predicted=s,
                ahead=bool(self.busy),
                ms=round(1000 * (now() - begin), 4),
            )

    def request(self, op, *args):
        with self.cv:
            if op == "status":
                return dict(
                    depth=self.depth,
                    version=self.version,
                    actual=self.state,
                    active=self.busy,
                    paused=self.paused,
                    queue=[
                        dict(
                            id=t["id"],
                            text=t["text"],
                            after=t["after"],
                            ready="cached" in t,
                            cancelling=t.get("cancel", False),
                        )
                        for t in self.q
                    ],
                    recent=list(self.done),
                )
            if op == "history":
                session, i = args
                rows = self.db.execute(
                    "SELECT ts,kind,detail FROM events WHERE session=? AND task=? ORDER BY rowid DESC LIMIT 64",
                    (session, int(i)),
                )
                return dict(events=[(a, b, json.loads(c)) for a, b, c in rows])
            if self.stop:
                raise ValueError("closing")
            result = {}
            if op == "repeat":
                session, i = args
                row = self.db.execute(
                    "SELECT detail FROM events WHERE session=? AND task=? AND kind='completed' ORDER BY rowid DESC LIMIT 1",
                    (session, int(i)),
                ).fetchone()
                if not row:
                    raise ValueError("no completed task")
                args = [json.loads(row[0])["summary"]["text"]]
                op = "add"
            if op in ("add", "priority"):
                if len(self.q) >= 32:
                    raise ValueError("queue full")
                text = args[0]
                if len(text) > 200:
                    raise ValueError("command too long")
                target = parse(text)
                deps = [int(x) for x in args[1:]]
                if any(
                    x not in [t["id"] for t in self.q] and not self.completed(x)
                    for x in deps
                ):
                    raise ValueError("unknown or failed dependency")
                self.seq += 1
                t = dict(id=self.seq, text=text, target=target, after=deps, at=now())
                pos = len(self.q)
                if op == "priority":
                    pos = max(
                        [int(bool(self.busy))]
                        + [j + 1 for j, u in enumerate(self.q) if u["id"] in deps]
                    )
                self.event(self.seq, "accepted", text=text, after=deps)
                self.q.insert(pos, t)
                result["id"] = self.seq
            elif op in ("cancel", "modify"):
                t = next((x for x in self.q if x["id"] == int(args[0])), None)
                if not t or t.get("cancel"):
                    raise ValueError("task not pending")
                if op == "modify":
                    if len(args) != 2 or len(args[1]) > 200:
                        raise ValueError("invalid edit")
                    t.update(target=parse(args[1]), text=args[1])
                    t.pop("cached", None)
                    self.event(t["id"], "modified", text=t["text"])
                else:
                    killed = {t["id"]}
                    for u in self.q[:]:
                        if u is t or killed.intersection(u["after"]):
                            killed.add(u["id"])
                            if self.busy and u["id"] == self.busy["id"]:
                                u["cancel"] = True
                            else:
                                self.finish(u, "cancelled" if u is t else "blocked")
                    result["affected"] = sorted(killed)
            elif op == "pause":
                self.paused = True
            elif op == "resume":
                self.paused = False
            elif op == "shutdown":
                if self.q or self.busy:
                    raise ValueError("drain or cancel queue first")
                self.stop = True
            else:
                raise ValueError("unknown operation")
            self.changed()
            return dict(ok=True, active=self.busy and self.busy["id"], **result)

    def completed(self, i):
        return (
            self.db.execute(
                "SELECT 1 FROM events WHERE session=? AND task=? AND kind='completed'",
                (self.root.name, i),
            ).fetchone()
            is not None
        )

    def take(self, observe):
        with self.cv:
            while True:
                self.cv.wait_for(lambda: self.stop or (self.q and not self.paused))
                if self.stop:
                    return
                t = self.q[0]
                if not all(self.completed(x) for x in t["after"]):
                    self.finish(t, "blocked")
                    continue
                self.state = observe()
                if goal(self.state, t["target"]):
                    self.finish(t, "completed")
                    continue
                cache = t.get("cached")
                hit = bool(cache and cache[0] == self.state and cache[1])
                try:
                    path = cache[1] if hit else plan(self.state, t["target"])[0]
                except ValueError:
                    self.finish(t, "unreachable")
                    continue
                i, a, b = path[0]
                if self.state[a][-1] != i:
                    raise RuntimeError("invalid source")
                self.busy = dict(
                    id=t["id"],
                    job=path[0],
                    text=t["text"],
                    base=self.state,
                    next=apply(self.state, a, b),
                    ahead=bool(hit and cache[3]),
                    version=self.version,
                )
                self.event(t["id"], "dispatch", **self.busy)
                self.changed()
                return self.busy.copy()

    def commit(self, state, ok, p99=None):
        with self.cv:
            t = self.q[0]
            if p99 is not None and self.limit:
                self.depth = (
                    max(1, self.depth - 1)
                    if p99 > 5.5
                    else min(self.limit, self.depth + 1)
                )
            self.version += 1
            self.state = state
            valid = ok and state == self.busy["next"]
            self.busy = None
            self.event(t["id"], "verified", actual=state, valid=valid)
            if not valid:
                self.finish(t, "failed")
                self.paused = True
                for u in self.q:
                    u.pop("cached", None)
            elif t.get("cancel"):
                self.finish(t, "cancelled")
            elif goal(state, t["target"]):
                self.finish(t, "completed")
            self.changed()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(1)
        try:
            args = json.loads(self.rfile.readline(4096))
            if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
                raise ValueError("string array required")
            value = self.server.broker.request(*args)
        except Exception as e:
            value = {"error": str(e)}
        self.wfile.write(json.dumps(value).encode() + b"\n")


def listen(b):
    path = b.root / "control.sock"
    server = socketserver.UnixStreamServer(str(path), Handler)
    os.chmod(path, 0o600)
    server.broker = b
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
