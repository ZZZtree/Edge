"""Sensor-only episodic store, validation gate and planner contract."""

import sqlite3, json, time, collections, math
from brain_link import out, run


def read(name):
    return [
        json.loads(s)
        for s in (out / (name + ".jsonl")).read_text(encoding="utf8").splitlines()
    ]


def group(obs):
    a, b, h = obs["size_mm"]
    return str((round((a + b) / 20), round(h / 10)))


class Memory:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """
  CREATE TABLE IF NOT EXISTS episode(id text primary key,bucket text,phase text,okA int,okB int);
  CREATE TABLE IF NOT EXISTS policy(ver int,bucket text,choice text,enabled int,primary key(ver,bucket));
  CREATE TABLE IF NOT EXISTS state(key text primary key,val text);"""
        )
        self.short = collections.deque(maxlen=8)
        self.world = {}
        self.rev = 0

    def see(self, obs, t):
        if obs:
            self.world = {"target": (t, obs)}
        return (
            self.world.get("target", (0, None))[1]
            if self.world and 0 <= t - self.world["target"][0] <= 0.25
            else None
        )

    def change(self, task):
        self.rev += 1
        self.short.clear()
        self.world.clear()
        self.short.append(task)
        return self.rev

    def fresh(self, v):
        return self.rev == v

    def log(self, ident, bucket, phase, a, b):
        assert phase in ("learn", "validate")
        self.db.execute(
            "insert or replace into episode values(?,?,?,?,?)",
            (ident, bucket, phase, a, b),
        )
        self.db.commit()

    def promote(self, ver):
        rows = list(
            self.db.execute(
                "select bucket,phase,count(*),sum(okA),sum(okB) from episode group by bucket,phase"
            )
        )
        val = {k: (a, b) for k, p, n, a, b in rows if p == "validate"}
        with self.db:
            self.db.execute("delete from policy where ver=?", (ver,))
            for k, p, n, a, b in rows:
                if p != "learn" or n < 2 or a == b:
                    continue
                x, y = val.get(k, (0, 0))
                self.db.execute(
                    "insert into policy values(?,?,?,?)",
                    (ver, k, "A" if a > b else "B", int((a - b) * (x - y) > 0)),
                )
            self.activate(ver)

    def activate(self, v):
        self.db.execute("insert or replace into state values('active',?)", (str(v),))
        self.db.commit()

    def recall(self, o):
        z = self.db.execute(
            "select choice from policy where enabled=1 and ver=(select val from state where key='active') and bucket=?",
            (group(o),),
        ).fetchone()
        return z[0] if z else ""


def build(rows):
    m = Memory(out / "experience.db")
    for v, ids in [(1, (0, 1, 3)), (2, (2, 4, 5))]:
        for r in rows:
            if r["n"] in ids:
                m.log(
                    str([r["i"], r["n"]]),
                    group(r["obs"]),
                    "learn" if r["n"] < 3 else "validate",
                    *(r["options"][k]["accept"] for k in "AB")
                )
        m.promote(v)
    print(list(m.db.execute("select * from policy")))
    m.db.close()
    return Memory(out / "experience.db")


def decode(raw):
    return raw.translate(str.maketrans("近降握捏升右持停观缺", "PDABLXHSIN"))


def match(code, goal):
    if goal in ["I", "S", "N"]:
        return code == goal
    return code.removeprefix("I") in ["PD" + k + "L" + goal + "H" for k in "AB"]


def command(r, form, hint=""):
    o = r["obs"]
    text = "抓起红色目标抬高10厘米，再向右移10厘米并保持"
    if form == "full":
        return json.dumps(
            dict(指令=text, 红色物体毫米=o, 右手关节弧度=r["joints"]),
            ensure_ascii=False,
        )
    return (
        "红色物体尺寸"
        + "×".join(str(round(x)) for x in o["size_mm"])
        + "毫米。"
        + ("经验建议" + ("握" if hint == "A" else "捏") + "。" if hint else "")
        + text
    )


if __name__ == "__main__":
    from brain_trial import RGBBench

    rows = read("filtered")
    assert len(rows) == 100
    m = build(rows)
    req = [dict(text="仅观察", mode="warm", goal="I")]
    test = [r for r in rows if r["n"] >= 6]
    for j, r in enumerate(test):
        if j % 4 == 0:
            b = RGBBench(r["i"])
        b.reset(dict(pose=r["pose"]))
        r["joints"] = b.d.qpos[27:54].round(4).tolist()
        if j % 4 == 3:
            b.close()
        hint = m.recall(r["obs"])
        for form in (["full", "short"] if j % 2 else ["short", "full"]) + (
            ["rsi"] if hint else []
        ):
            req.append(
                dict(
                    mode=form,
                    key=[r["i"], r["n"]],
                    text=command(r, form, hint if form == "rsi" else ""),
                    goal="X",
                    hint=hint if form == "rsi" else "",
                )
            )
    for g, commands in [
        ("S", ["立即暂停", "撤销刚才的搬运", "停止动作"]),
        ("I", ["只观察物体", "只看一下红色物体，不要移动", "观察桌面"]),
        (
            "N",
            [
                "看不到目标，抓起红色物品",
                "目标不可见，执行抓取",
                "场景中没有红色物体，抬起红色物品",
            ],
        ),
        (
            "",
            [
                "红色物体20×20×75毫米，只抓起抬高10厘米保持，不要右移",
                "抓住可见红色物体抬高十厘米后保持",
                "仅把红色物体拿起来，抬高后保持",
            ],
        ),
    ]:
        for t in commands:
            req.append(dict(mode="other", text=t, goal=g))
    for r in test[::4]:
        req.append(
            dict(
                mode="letters",
                key=[r["i"], r["n"]],
                text=command(r, "short"),
                goal="X",
                base=True,
            )
        )
    run(req, "plans")
