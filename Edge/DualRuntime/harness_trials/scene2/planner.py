from dualloop.brain import Brain
from pathlib import Path
import json,os,time
root=Path(__file__).parent
os.environ.update(DUAL_REQ_LOG=str(root/'planreq.log'),DUAL_STD_LOG=str(root/'planbrain.log'))
sys='场景图每行是编号、图像中心像素、基座坐标米或null。对指定编号，缺坐标输出观，有坐标且第二个分量y为正用左手，负用右手。只答左、右或观。'
def message(nodes,key):
 return dict(system=sys,text='图='+json.dumps([[n['id'],n['center_px'],n['base_m']] for n in nodes],separators=(',',':'))+'。编号'+str(key)+'用哪只手？',grammar='root ::= [左右观]')
def cases():
 for seed in [9127,9128,9129]:
  graphs=json.loads((root/f'run{seed}_1/graphs.json').read_text())
  for target in ['左','右','观']:
   for g in graphs:
    ns=g['nodes']
    candidates=[n for n in ns if ('观' if n['base_m'] is None else '左' if n['base_m'][1]>0 else '右')==target]
    if len(ns)>=4 and candidates:
     yield seed,g['frame'],ns,candidates[0],target
     break
if __name__=='__main__':
 b=Brain()
 try:
  b(message([dict(id=999,center_px=[0,0],base_m=None)],999))
  with (root/'planning.jsonl').open('w') as out:
   for i,(seed,frame,ns,n,y) in enumerate(cases()):
    for mode in ['full','slice'][::1 if i%2==0 else -1]:
     q=message(ns if mode=='full' else [n],n['id'])
     t=time.perf_counter(); ans=b(q).strip();ms=(time.perf_counter()-t)*1000
     row=dict(seed=seed,frame=frame,mode=mode,id=n['id'],length=len(q['text']),expected=y,answer=ans,correct=ans==y,ms=ms)
     print(json.dumps(row,ensure_ascii=False),file=out,flush=True);print(row,flush=True)
 finally:b.close()
