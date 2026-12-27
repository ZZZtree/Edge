"""Analysis only. Use the original Qwen decision and RGBD features; inactive arm holds."""
from . import shape_test
from .shape_scene import create
from .rgbd_rig import scan_pose
from .shape_preview import preview
from .bimanual import arm_batch,execute,DATA,np
from unittest.mock import patch
import json,sys
def main():
    src=DATA/sys.argv[1];base=DATA/sys.argv[2];base.mkdir()
    adapt=shape_test.adapt
    for row in map(json.loads,(src/'rows.jsonl').open()):
        if row['ok'] or row.get('raw') not in ('左','右') or row['error'] not in ('limit','ik_residual','discontinuous'):continue
        j='左右'.index(row['raw'])
        def isolate(w,offs,turns):
            offs[1-j]=[0.,0.]
            turns[1-j]=(0.,np.zeros(2))
            adapt(w,offs,turns)
        seed=row['seed'];dx=row['dx']
        w,l=create(seed,0)
        y=np.random.default_rng(seed).integers(-30,31,2)
        w.reset([[dx,int(v)] for v in y])
        assert np.allclose(w.d.xpos[w.body,:2]*1000,row['xy'],atol=.06)
        scan_pose(w);scan_pose(w,True)
        path=base/row['run'];path.mkdir()
        obs=json.loads((src/row['run']/'result.json').read_text())['objects']
        steps=[arm_batch([row['raw']],[j])]
        r=dict(seed=seed,dx=dx,hand=row['raw'],run=row['run'],ok=False,attempts=[])
        try:
            with patch.object(shape_test,'adapt',isolate):
                preview(w,obs,steps,path,r['attempts'])
            execute(w,steps,path)
            r['ok']=True
        except (ValueError,RuntimeError) as e:r['error']=str(e)
        r['status']=w.status()
        np.savez_compressed(path/'replay.npz',q=np.array(w.snapshots+[w.d.qpos.copy()]))
        with (base/'rows.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
        print(seed,dx,row['raw'],r.get('error','ok'),flush=True)
if __name__=='__main__':main()
