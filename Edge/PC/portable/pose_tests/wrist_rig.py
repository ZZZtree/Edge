"""Simulation-only nominal mounts in link7 coordinates. Units m."""
import numpy as np
import os

def mount(world):
    if os.getenv("CROWD_RIG","wrist") == "fixed":
        return
    for j,(link,p,axis) in enumerate([
        ("l_arm_link7",[.04,0,.085],[-1.30,-.22,.425]),
        ("r_arm_link7",[-.055,.085,0],[.190,.026,.106]),
    ]):
        camera=world.find("camera[@name='view%d']"%j)
        world.remove(camera)
        world.find(".//body[@name='%s']"%link).append(camera)
        z=-np.array(axis)/np.linalg.norm(axis)
        x=np.cross([0,1,0],z)
        x/=np.linalg.norm(x)
        camera.set("pos"," ".join(map(str,p)))
        camera.set("xyaxes"," ".join(map(str,np.r_[x,np.cross(z,x)])))
