from angle_rsi import *
from brain_stack import decode, match
import subprocess
sizes.update(objects)
rows=read("pool")
work=Path.home()/"EdgeHarness-NDcwgT/v2.2-pool"
proc=subprocess.Popen(["bash","v23/env.sh",str(Path.cwd()/"bus_orin_intent.py")],cwd=work,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
try:
 for i,j in [(91,1),(93,0),(94,1),(96,5)]:
  b=AngleArm(i)
  seed,pos,arm=scene_data(i,j)
  o=reset(b,pos,seed,arm)
  k=configure(b,o,2)
  text="红色物品尺寸"+str(o['size_mm'])+"毫米。抓起红色目标抬高10厘米，再向右移10厘米并保持。当前手型建议"+('握' if k=='A' else '捏')
  print(json.dumps(dict(id=i,text=text,intent=True)),file=proc.stdin,flush=True)
  answer=next(l for l in proc.stdout if l.startswith('OUT='))
  intent=json.loads(answer[4:]);code=("PD"+k+"LXH") if intent=="搬" else "N"
  rec=dict(seed=seed,code=code,hand=k,preview=[],committed=False)
  if match(code,'X') and code[2]==k:
   for v in [[0]*6]+[v for _,_,_,v in suggest(o,[r for r in rows if r['i']!=i])]:
    check=attempt(b,o,v)
    assert check['code']==code
    rec['preview'].append(check['reason'])
    if check['reason']=='target_changed':break
    if check['accept']:
     z=attempt(b,o,v,True);rec.update(committed=True,passed=z['accept'] and z['audit_ok'],delta=z['delta']);break
  else: rec['reject']='plan or hand mismatch'
  print(json.dumps(rec),flush=True)
  b.close()
finally:
 proc.stdin.close();proc.wait(timeout=30)
