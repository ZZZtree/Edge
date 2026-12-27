import time,cv2,base64,json,requests,sys,itertools
import numpy as np
from pathlib import Path
from detector import World
from graph import segment
from refine import guided
from time import perf_counter as clock
root=Path(__file__).parent
cv2.setNumThreads(1)
def features(net,views,cams,mode):
 objs=[]
 for label,score,box in net(views[:1])[0]:
  if score<.045 or label in ('robot hand','robot arm','table'):continue
  x,y,w,h=box
  if not (205<y+h/2<420 and 38<w<330 and 12<h<75 and w>1.25*h):continue
  if mode=='box':
   uv=np.array([x+w/2,y+h/2])
   color=np.median(views[0][y+h//3:y+2*h//3,x+w//3:x+2*w//3].reshape(-1,3),axis=0)
  else:
   m=segment(views[0],box)
   if m is None:continue
   uv,color,area,mask,a,b=m
   color=np.median(views[0][b:b+len(mask),a:a+mask.shape[1]][mask>0],axis=0)
  objs.append(dict(uv=uv,color=color))
 if mode=='geo':objs=guided(cams,views,[objs,[],[]])
 result=[]
 for o in objs:
  hue=cv2.cvtColor(np.uint8([[o['color']]]),cv2.COLOR_RGB2HSV)[0,0,0]
  color='橙' if 5<=hue<=30 else '绿' if 35<=hue<=90 else '蓝' if 90<hue<135 else '其他'
  p=o.get('xyz')
  ent=[color,*np.rint(o['uv']/[.96,.60]).astype(int).tolist()]
  if mode=='geo':ent.append(None if p is None else np.rint(p*1000).astype(int).tolist())
  result.append(ent)
 return result
def call(net,views,cams,mode):
 start=clock();content=[];info=None
 if mode in ('rgb','head'):
  for v in (views if mode=='rgb' else views[:1]):
   data=base64.b64encode(cv2.imencode('.png',v[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])[1]).decode()
   content.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+data)))
  source='图片依次是头部、左腕和右腕。以第一张图为准，腕部作辅助。' if mode=='rgb' else '这是头部相机图像。'
 else:
  info=features(net,views,cams,mode)
  source='头部图像目标列表[颜色,x,y'+('，可选的三维坐标毫米' if mode=='geo' else '')+']：'+json.dumps(info,ensure_ascii=False,separators=(',',':'))
 content.append(dict(type='text',text=source+'找到桌面上横放的橙色短圆柱，忽略机械手指和背景。返回它在头部画面的中心点，横纵坐标分别归一化到0至999，原点在左上。左半边用L，右半边用R。格式为L 123 456或R 678 456。如果没有橙色短圆柱只输出N。'))
 payload=dict(messages=[dict(role='user',content=content)],temperature=0,max_tokens=16,cache_prompt=False,grammar='root ::= "N" | [LR] " " [0-9] [0-9] [0-9] " " [0-9] [0-9] [0-9]')
 mid=clock()
 r=requests.post('http://127.0.0.1:18391/v1/chat/completions',json=payload,timeout=120).json()
 if 'choices' not in r:raise RuntimeError(str(r)[:350])
 ans=r['choices'][0]['message']['content'].strip()
 return dict(mode=mode,info=info,ans=ans,ms=(clock()-start)*1e3,prep=(mid-start)*1e3,usage=r['usage'],timings=r.get('timings'))
def main():
 net=World()
 for _ in range(4):net(np.load(root/'case00.npz')['rgb'][:1])
 modes=['rgb','box','seg','geo','head']
 with (root/'answers.jsonl').open('a') as f:
  for i in range(19):
   d=np.load(root/f'case{i:02d}.npz');v,c=d['rgb'],d['cams']
   for mode in modes[i%5:]+modes[:i%5]:
    r=call(net,v,c,mode);r['i']=i
    print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
    print(i,mode,r['ans'],round(r['ms']),r['usage']['prompt_tokens'],flush=True)
if __name__=='__main__':main()
