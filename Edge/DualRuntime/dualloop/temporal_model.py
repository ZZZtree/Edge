"""Task-conditioned three-placement actor and two-step value estimator."""
import json,time
import numpy as np
from pathlib import Path
base=Path(__file__).parent/'dual_data'/'temporal_v1'
K=(0,-1,1)
def read(f): return json.loads(f.read_text())
def encode(obs,nodes,history=()):
    x,y=nodes[0]['dst'];u,v=nodes[1]['dst']
    z=np.zeros((5,8),dtype=np.float32)
    for i,o in enumerate(obs):
        z[i,:4]=[(o['x']-480)/100,(o['y']-390)/80,(o['diameter']-45)/20,(o['length']-110)/40]
    z[2,:2]=[(x-480)/60,(y-240)/60]
    z[3,:2]=[(u-x)/60,np.clip((v-y)/100,-2,2)]
    for k,reason in history:
        z[4,K.index(k)]=1
        z[4,3+['ik','empty','slip','place','other'].index(reason if reason in ['ik','empty','slip','place'] else 'other')]=1
    return z
class Policy:
    def __init__(self):
        import onnxruntime as ort
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        self.net=ort.InferenceSession(str(base/'temporal.onnx'),opts,providers=['CPUExecutionProvider'])
    def select(self,obs,nodes,history=(),mode='joint'):
        z=encode(obs,nodes,history)
        if mode=='no_future':z[3]=0
        if mode=='no_history':z[4]=0
        if not np.isfinite(z).all():raise ValueError('invalid observation')
        a,q=self.net.run(None,{'tokens':z[None]})
        score=a[0] if mode=='actor' else q[0] if mode=='critic' else a[0]+q[0]
        if not np.isfinite(score).all():raise ValueError('invalid score')
        excluded={k for k,_ in history}
        return next((K[i] for i in np.argsort(-score) if K[i] not in excluded),None),score.tolist()
