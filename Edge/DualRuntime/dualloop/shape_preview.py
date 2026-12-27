"""Bounded simulation only. Never replay a failed action in the live state."""
import copy,time
from .shape_test import motion,execute,np

def preview(w,obs,steps,path,attempts):
    original=obs
    for index in range(3):
        center=index==1
        if index==2:
            obs=copy.deepcopy(original)
            for o in obs:
                c=o['candidates'][0]
                # Alternate band at least 6 mm from both prior choices.
                alt=next((x for x in o['candidates'] if abs(x['along']-c['along'])>=6 and abs(x['along'])>=6),None)
                if alt is not None:o['candidates'].insert(0,alt)
        # Work on an independent physical state. Kinematics scratch is used serially.
        trial=copy.copy(w)
        trial.d=copy.copy(w.d)
        trial.cmd=w.cmd.copy()
        trial.goal=w.goal.copy()
        trial.tail=w.tail[-210:]
        trial.snapshots=[]
        trial.events=[]
        trial.monitor=None
        trial.collision=None
        tag=['profile','center','alternate'][index]
        dest=path/tag
        dest.mkdir()
        t=time.monotonic()
        event=dict(mode=tag,ok=False,selected=[dict(o['candidates'][0],along=0,xy=o['center']) if center else o['candidates'][0] for o in obs])
        attempts.append(event)
        try:
            turns=motion(trial,obs,center,{j for _,_,hands in steps for j in hands})
            execute(trial,steps,dest)
            event['ok']=True
            w.path=trial.path
            w.path_cmd=trial.path_cmd
            return turns
        except (ValueError,RuntimeError) as exc:
            event['error']=str(exc)
            if index==2:raise
        finally:
            event.update(status=trial.status(),ms=round((time.monotonic()-t)*1000))
            np.savez_compressed(dest/'preview.npz',q=np.array(trial.snapshots))
