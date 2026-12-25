import os,sys,json
from pathlib import Path
d=Path(__file__).resolve().parent
sys.path[:0]=[str(Path.cwd()/'rc365/brain9_v1'),str(d.parents[1])]
import loop
assert Path(loop.__file__).parent.name=='brain9_v1'
os.environ['REQUEST_LOG']=str(d/'one_last.jsonl')
from edgeharness import backend as e
try:
 req=json.load(sys.stdin)
 intent=req['mode']=='intent'
 raw=e.ask(17 if intent else 16,1,req['system'],req['user'],'root ::= [停观提搬拒]' if intent else 'root ::= [近降握捏升右持停观缺]{1,8}',None)
 print('ANSWER='+json.dumps(raw),flush=True)
finally:e.f.close();e.s.close();e.x.close()
