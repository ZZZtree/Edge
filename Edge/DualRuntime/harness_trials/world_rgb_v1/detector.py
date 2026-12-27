from pathlib import Path
import torch,numpy as np,cv2
root=Path(__file__).parent
class World:
 def __init__(self):
  from ultralytics import YOLOWorld
  self.net=YOLOWorld(str(root/'yolov8s-worldv2.pt')).model.eval().cuda()
  self.words,emb=torch.load(root/'emb.pt',weights_only=True)
  self.net.txt_feats=emb.unsqueeze(0).cuda()
  self.net.model[-1].nc=len(self.words)
  self.net.fuse(verbose=False)
  self.net.half()
  self.net.txt_feats=self.net.txt_feats.half()
 @torch.inference_mode()
 def __call__(self,views):
  x=np.stack([cv2.resize(im,(640,400)) for im in views])
  x=np.pad(x,((0,0),(8,8),(0,0),(0,0)),constant_values=114)
  inputs=torch.from_numpy(x).cuda().permute(0,3,1,2).half()/255
  outs=self.net(inputs)[0].float().cpu().numpy()
  result=[]
  for out in outs:
   boxes=out[:4].T.copy()
   boxes[:,1]-=8
   boxes[:,:2]-=boxes[:,2:]/2
   boxes*=1.5
   scores=out[4:].max(0)
   labels=out[4:].argmax(0)
   ids=np.flatnonzero(scores>.015)
   keep=cv2.dnn.NMSBoxes(boxes[ids].tolist(),scores[ids].tolist(),.015,.45)
   result.append([(self.words[labels[i]],float(scores[i]),boxes[i].round().astype(int).tolist()) for i in [ids[j] for j in keep]])
  return result
if __name__=='__main__':
 net=World()
 for items in net(np.load(root/'r_9311.npz')['rgb']):
  print([(s,round(v,3),b)for s,v,b in items][:24])
