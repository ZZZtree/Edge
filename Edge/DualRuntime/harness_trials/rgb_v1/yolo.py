from pathlib import Path
import numpy as np,cv2,ctypes as ct,tensorrt as trt
class Detector:
 def __init__(self):
  self.log=trt.Logger(trt.Logger.ERROR)
  self.rt=trt.Runtime(self.log)
  self.engine=self.rt.deserialize_cuda_engine((Path.home()/'EdgeHarness-NDcwgT/v2.2-pool/vision.plan').read_bytes())
  self.ctx=self.engine.create_execution_context()
  self.lib=ct.CDLL('libcudart.so')
  self.stream=ct.c_void_p()
  self.check(self.lib.cudaStreamCreate(ct.byref(self.stream)))
  self.ptr=[]
  for name,shape in [('images',(1,3,640,640)),('output',(1,8400,85))]:
   assert tuple(self.engine.get_tensor_shape(name))==shape
   p=ct.c_void_p()
   self.check(self.lib.cudaMalloc(ct.byref(p),int(np.prod(shape))*4))
   self.ptr.append(p)
   assert self.ctx.set_tensor_address(name,p.value)
  self.out=np.empty(shape,np.float32)
  self.grid=np.concatenate([np.indices((640//s,640//s))[::-1].reshape(2,-1).T for s in [8,16,32]])
  self.step=np.concatenate([np.full((640//s)**2,s) for s in [8,16,32]])[:,None]
 def check(self,r):
  if r:raise RuntimeError(r)
 def close(self):
  for p in self.ptr:self.check(self.lib.cudaFree(p))
  self.check(self.lib.cudaStreamDestroy(self.stream))
 def __call__(self,im):
  x=np.full((640,640,3),114,np.uint8)
  x[:400]=cv2.resize(im,(640,400))[:,:,::-1]
  x=np.ascontiguousarray(x.transpose(2,0,1),np.float32)
  self.check(self.lib.cudaMemcpyAsync(self.ptr[0],ct.c_void_p(x.ctypes.data),x.nbytes,1,self.stream))
  assert self.ctx.execute_async_v3(self.stream.value)
  self.check(self.lib.cudaMemcpyAsync(ct.c_void_p(self.out.ctypes.data),self.ptr[1],self.out.nbytes,2,self.stream))
  self.check(self.lib.cudaStreamSynchronize(self.stream))
  o=self.out[0]
  score=o[:,4]*o[:,5:].max(1)
  idx=score>=.1
  p=o[idx];s=score[idx]
  xy=(p[:,:2]+self.grid[idx])*self.step[idx]*1.5
  wh=np.exp(p[:,2:4])*self.step[idx]*1.5
  boxes=np.c_[xy-wh/2,wh]
  keep=cv2.dnn.NMSBoxes(boxes.tolist(),s.tolist(),.1,.45)
  return [[*boxes[i],float(s[i]),int(p[i,5:].argmax())] for i in keep]
if __name__=='__main__':
 import glob
 d=Detector()
 for im in np.load(sorted(glob.glob('s_*'))[0])['rgb']:
  print(d(im)[:4],d.out[0,:,:4].min(),d.out[0,:,:4].max(),d.out[0,:,4].max())
 d.close()
