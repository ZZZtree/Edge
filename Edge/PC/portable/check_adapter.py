"""Offline interface example. No inference or hardware control."""
from robots.marvin import adapter
from math import isfinite

def prepare(robot, skill):
    if skill not in robot.describe()["skills"]:
        raise ValueError(skill)
    targets = robot.hand_targets(skill)
    if not all(map(isfinite, targets.values())):
        raise ValueError("nonfinite joint target")
    return targets

if __name__ == "__main__":
    import ast
    from pathlib import Path
    from math import radians
    base=Path(__file__).resolve().parent.parent/"MotionRuntime/grasp13"
    tree=ast.parse((base/"sim.py").read_text(encoding="utf-8-sig"))
    poses=[ast.literal_eval(n.value.elts[1]) for n in ast.walk(tree) if isinstance(n,ast.Return) and isinstance(n.value,ast.Tuple) and len(n.value.elts)==2 and isinstance(n.value.elts[1],ast.List)]
    for skill in adapter.POSES:
        template=next(p for p in poses if len(p)==6 and (p[2]==0)==(skill=="pinch"))
        targets=prepare(adapter,skill)
        assert list(targets.values())==[radians(a) for i,x in enumerate(template[:5]) for a in (template[5] if i==0 else 0,x,x,x)]
        print(skill,len(targets))
