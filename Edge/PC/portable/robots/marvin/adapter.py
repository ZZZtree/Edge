from pathlib import Path
from xml.etree import ElementTree
from math import radians

MODEL = Path(__file__).parent / "model/Mujoco/fixture_marvin_5dof_021pro_sim.xml"
POSES = {"side_grasp": (30,40,40,40,40,45), "pinch": (24,40,0,0,0,45)}

def describe():
    root = ElementTree.parse(MODEL).getroot()
    folder = MODEL.parent / root.find("compiler").get("meshdir")
    meshes = [folder/m.get("file") for m in root.findall("asset/mesh") if m.get("file")]
    missing = [str(p) for p in meshes if not p.is_file()]
    if missing:
        raise FileNotFoundError(missing)
    joints = [p.get("joint") for p in root.findall("actuator/position")]
    return dict(model=root.get("model"), mesh_refs=len(meshes), joints=joints,
                skills=list(POSES), backend="simulation_only")

def hand_targets(skill):
    """Raw right-hand template in radians for grasp13, before servo compensation."""
    names = [j for j in describe()["joints"] if j.startswith("r_") and not j.startswith("r_arm_")]
    if len(names)!=20 or len(set(names))!=20:
        raise ValueError("unexpected hand layout")
    pose = POSES[skill]
    return {name:radians((pose[5] if i==0 else 0) if i%4==0 else pose[i//4])
            for i,name in enumerate(names)}
