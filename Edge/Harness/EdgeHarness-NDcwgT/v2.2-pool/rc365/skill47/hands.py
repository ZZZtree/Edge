from physics import trial,rows,out
from skill_runtime import Gate,Job,expand
import re,json
gate=Gate()
def execute(r,kind,text):
 job=Job(kind+str(r['case']),frozenset(['R']),revision=gate.rev)
 assert gate.admit(job)=='start'
 try:
  code=expand(text)
  result=trial(r['case'],6,code,r['expected'])
 except ValueError:result={'ok':False,'error':'bad output'}
 gate.finish(job,result['ok'])
 return dict(result,kind=kind,text=text)
with (out/'hands.jsonl').open('w') as f:
 for r in rows('named.jsonl'):
  name=re.findall('拇指|食指|中指|无名指|小指',r['user'])
  angle=re.findall('[0-9]+度',r['user'])
  assert len(name)==len(angle)==1
  for kind,txt in [('model',r['raw']),('literal',name[0]+angle[0])]:
   print(json.dumps(execute(r,kind,txt),ensure_ascii=False),file=f,flush=True)
