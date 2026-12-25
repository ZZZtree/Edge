from range_safe import *

for row in map(json.loads, (folder / "confirm81.jsonl").open()):
    if row["seed"] not in [194145, 194146]:
        continue
    sizes.update(new)
    b = RepairArm(81)
    o = observe(b, row["pos"], row["seed"])
    v = row["safe"]["trace"][-1]["v"]
    b.axis = o["yaw"]
    k = configure(b, o, 0)
    y, p, x, z, s = v
    b.config = (y, p, x / 1000, z / 1000)
    b.shift = s / 1000
    sim = Servo(b, o, "PD" + k + "LXH")
    r = sim.test()
    print(
        row["seed"],
        r["audit_ok"],
        sum(g and 90 <= d[2] <= 110 for g, _, d in sim.audit[-42:]),
        sum(c for _, c, _ in sim.audit),
    )
    b.close()
