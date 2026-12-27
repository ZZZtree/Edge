"""Bounded conditional joint policy; one continuous proposal per finger mode."""
import numpy as np
def features(o):
    return np.array([(o['diameter']-39)/9,(o['length']-112)/36,(o['x']-450)/75,(o['y']-385)/45],np.float32)
class Actor:
    def __init__(self,folder):
        import onnxruntime as ort
        opt=ort.SessionOptions();opt.intra_op_num_threads=1;opt.inter_op_num_threads=1
        self.model=ort.InferenceSession(str(folder/'actor.onnx'),opt,providers=['CPUExecutionProvider'])
    def generate(self,o):
        from .actor_sim import bounded
        x=features(o)
        if not np.all(np.isfinite(x)):raise ValueError('bad RGB input')
        params,scores=self.model.run(None,{'obs':x[None,:]})
        if not np.all(np.isfinite(params)) or not np.all(np.isfinite(scores)):raise ValueError('bad policy result')
        return [bounded(int(i),params[0,i]) for i in np.argsort(-scores[0])],scores[0].tolist()
