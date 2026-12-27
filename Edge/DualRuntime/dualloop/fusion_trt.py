"""Optional Jetson GPU backend, using existing PyTorch CUDA allocator."""
import sys,time,json
from pathlib import Path
import torch as t,numpy as np,tensorrt as trt
from .fusion_features import Ranker,features
class TRT:
    def __init__(self,root,build=False):
        self.logger=trt.Logger(trt.Logger.ERROR)
        path=root/'rank.plan'
        if build:
            builder=trt.Builder(self.logger)
            net=builder.create_network(0)
            parser=trt.OnnxParser(net,self.logger)
            if not parser.parse((root/'rank.onnx').read_bytes()):
                raise ValueError([str(parser.get_error(i)) for i in range(parser.num_errors)])
            cfg=builder.create_builder_config()
            cfg.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE,64*1024*1024)
            cfg.builder_optimization_level=2
            cfg.set_flag(trt.BuilderFlag.FP16)
            engine=builder.build_serialized_network(net,cfg)
            if engine is None:raise RuntimeError('TensorRT build failed')
            path.write_bytes(bytes(engine))
        self.runtime=trt.Runtime(self.logger)
        self.engine=self.runtime.deserialize_cuda_engine(path.read_bytes())
        self.ctx=self.engine.create_execution_context()
        self.buffers={}
        for i in range(self.engine.num_io_tensors):
            key=self.engine.get_tensor_name(i)
            assert self.engine.get_tensor_dtype(key)==trt.float32
            buf=t.empty(tuple(self.engine.get_tensor_shape(key)),device='cuda')
            self.buffers[key]=buf
            assert self.ctx.set_tensor_address(key,buf.data_ptr())
        with np.load(root/'bank.npz') as data:self.bank=dict(data)
    def predict(self,obs,actions):
        x=features(obs,actions,self.bank)
        self.buffers['features'].copy_(t.from_numpy(x))
        if not self.ctx.execute_async_v3(t.cuda.current_stream().cuda_stream):raise RuntimeError('TensorRT enqueue')
        z=self.buffers['score'].cpu().numpy()
        if not np.isfinite(z).all():raise ValueError('invalid TensorRT scores')
        return np.argsort(-z,kind='stable').tolist(),z,self.buffers['risk'].cpu().numpy()
if __name__=='__main__':
    base=Path(__file__).parent/'dual_data'
    path=base/sys.argv[2]
    summary=json.loads((path/'summary.json').read_text())
    rows=[json.loads((base/sys.argv[1]/f'{s}.json').read_text()) for s in summary['splits']['test']]
    cpu=Ranker(path)
    gpu=TRT(path,True)
    result={}
    for key,backend in [('ort',cpu),('trt',gpu)]:
        durations=[]
        for i in range(550):
            r=rows[i%len(rows)]
            t0=time.perf_counter_ns();backend.predict(r['obs'],r['actions'])
            durations.append((time.perf_counter_ns()-t0)*1e-6)
        result[key]=np.percentile(durations[50:],[50,95,99]).tolist()
    diffs=[]
    for r in rows:
        u,v=[b.predict(r['obs'],r['actions']) for b in [cpu,gpu]]
        diffs.append([abs(u[1]-v[1]).max(),int(u[0][0]!=v[0][0])])
    result.update(max_delta=float(max(x[0] for x in diffs)),changed=sum(x[1] for x in diffs))
    print(result)
    (path/'backend.json').write_text(json.dumps(result))
