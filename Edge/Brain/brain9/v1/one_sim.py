"""Live one-case simulation. No real robot interface. Only the built-in carry task is accepted."""
import sys,os,json,subprocess,argparse,time
from pathlib import Path
from angle_rsi import AngleArm,objects,read,sizes,reset
from brain_stack import match,decode
from live9 import test
d=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--size-id',type=int,choices=objects,default=91)
ap.add_argument('--scene',type=int,choices=range(6),default=1)
ap.add_argument('--model',choices=['base','sft'],default='sft')
ap.add_argument('--policy',choices=['fixed','rsi'],default='rsi')
ap.add_argument('--hybrid',action='store_true')
a=ap.parse_args()
rows=read('pool')
r=next(z for z in rows if z['i']==a.size_id and z['j']==a.scene)
sizes.update(objects)
b=AngleArm(a.size_id)
try:
 o=reset(b,r['pos'],r['seed'],r['arm'])
 if not o:raise RuntimeError('no observation')
 q=next(x for x in map(json.loads,open(d/'aligned.jsonl')) if x['id']==r['seed'])
 q['user']=f'横放红色物体，宽{round(o["width"])}毫米，长{round(o["length"])}毫米，朝向{round(o["yaw"])}度。'+q['user'].split('。',1)[1]
 if a.hybrid:
  from angle_rsi import configure
  hand=configure(b,o,2)
  q['system']=next(x for x in map(json.loads,open(d/'native_input.jsonl')) if x['mode']=='intent')['system']
  q['mode']='intent'
  q['user']='红色物体尺寸'+'×'.join(str(round(x)) for x in o['size_mm'])+'毫米。'+q['user'].split('。',1)[1]+'。当前手型建议'+('握' if hand=='A' else '捏')
 env=os.environ.copy()
 env.pop('EDGE_BRAIN_LORA',None)
 if a.model=='sft':env['EDGE_BRAIN_LORA']=str(d/'brain9.gguf')
 cp=subprocess.run(['bash','v23/env.sh',str(d/'one_ask.py')],cwd=Path.home()/'EdgeHarness-NDcwgT/v2.2-pool',env=env,input=json.dumps(q),text=True,stdout=subprocess.PIPE,check=True,timeout=180)
 pred=json.loads(next(l[7:] for l in cp.stdout.splitlines() if l.startswith('ANSWER=')))
 code=('PD'+hand+'LXH' if pred=='搬' else 'N') if a.hybrid else decode(pred)
 if not match(code,'X'):out=dict(ok=False,reason='invalid_plan')
 elif code.startswith('I') and not b.observe(b.d):out=dict(ok=False,reason='lost')
 else:out=test(b,o,r,code.removeprefix('I')[2],a.policy,[z for z in rows if z['i']!=a.size_id])
 print(json.dumps(dict(seed=r['seed'],command=q['user'],observation=o,model=a.model,policy=a.policy,hybrid=a.hybrid,code=code,pred=pred,outcome=out),ensure_ascii=False,default=int))
finally:b.close()
