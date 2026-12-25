from angle_rsi import AngleArm,objects,sizes,read,reset
from pathlib import Path
import json
from concurrent.futures import ProcessPoolExecutor
d=Path("brain9")
def collect(i):
 sizes.update(objects)
 b=AngleArm(i)
 data=[]
 try:
  for r in read("pool"):
   if r["i"]!=i:continue
   o=reset(b,r['pos'],r['seed'],r['arm'])
   assert o==r['o']
   data.append(dict(seed=r['seed'],i=i,j=r['j'],o=o))
 finally:b.close()
 return data
if __name__=='__main__':
 system=json.loads(next(open('results/brain3/plans_native.jsonl',encoding='utf8')))['system']
 cmds=['抓起红色目标抬高10厘米，再向右移10厘米并保持','拿起目标上移和右移各100毫米并拿稳','上提一分米再往右搬一分米，保持抓取','握住后向上十厘米再向右平移十厘米','抓住物体升高100毫米，然后右移10cm保持','垂直提起十厘米，再朝右挪十厘米，保持']
 with ProcessPoolExecutor(3) as pool:
  scenes=sum(pool.map(collect,objects),[])
 (d/'observations.json').write_text(json.dumps(scenes))
 with (d/'requests.jsonl').open('w',encoding='utf8') as f:
  for r in scenes:
   o=r['o']
   for mode in ['original','width']:
    x='红色物体尺寸'+'×'.join(str(round(x)) for x in o['size_mm'])+'毫米。'
    if mode=='width':x=f'横放红色物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'
    print(json.dumps(dict(id=r['seed'],mode=mode,system=system,user=x+cmds[r['j']]),ensure_ascii=False),file=f)
 print(len(scenes),'scenes')
