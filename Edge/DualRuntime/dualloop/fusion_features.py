"""Deployment features. No MuJoCo imports, scenario ids, goal measurements or labels."""
import numpy as np

def geometry(o):
    return np.array([(o['diameter']-46)/8,(o['length']-110)/34,(o['x']-455)/78,(o['y']-385)/45],np.float32)

def features(obs,actions,bank,exclude=None):
    g=geometry(obs)
    a=np.asarray(actions,dtype=np.float32)/[7.,9.,6.,6.]
    if not np.isfinite(g).all() or a.shape!=(8,4) or not np.array_equal(actions,bank['actions']):
        raise ValueError('invalid proposal set')
    # Leave the complete source scene out of training-time memory.
    dist=np.sum(((bank['g']-g)*[1.6,.5,.6,.6])**2,axis=1)
    ids=np.arange(len(dist))
    if exclude is not None:ids=ids[ids!=exclude]
    nn=ids[np.argsort(dist[ids])[:12]]
    w=1/(.20+dist[nn])
    h=(w@bank['y'][nn]+.5)/(w.sum()+1)
    mem=np.column_stack([h-.5,h-h.mean()])
    return np.column_stack([np.tile(g,(len(a),1)),a,mem]).astype(np.float32)

class Ranker:
    def __init__(self,folder):
        import onnxruntime as ort
        opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
        self.net=ort.InferenceSession(str(folder/'rank.onnx'),opts,providers=['CPUExecutionProvider'])
        with np.load(folder/'bank.npz') as data:self.bank=dict(data)
    def predict(self,obs,actions):
        x=features(obs,actions,self.bank)
        scores,risks=self.net.run(None,{'features':x})
        if not np.isfinite(scores).all():raise ValueError('invalid scores')
        return np.argsort(-scores,kind='stable').tolist(),scores,risks
