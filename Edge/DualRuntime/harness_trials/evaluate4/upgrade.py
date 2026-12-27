from pathlib import Path
import os
C=Path(os.environ['C'])
s=(C/'evaluator_v1.py').read_text()
s=s.replace('class Monitor:',"""if __package__:
    from .contracts import compile_effects,STEPS,summarize,compare
else:
    from contracts import compile_effects,STEPS,summarize,compare

class Monitor:
    def bind(self,graph,obs):
        self.contracts=compile_effects(graph,obs)
        return self.contracts
""")
s=s.replace("expected='released_stable_at_goal'","expected=STEPS[stage],observed=compare(stage,feat,2 if ref.y>0 else 3,status)")
s=s.replace("        audit=status", """        event['difference']=summarize(h,2 if ref.y>0 else 3)
        event['difference']['steps'][-1]['observed']=event['observed']
        if reason in ('stale','stalled','model_conflict','unstable'):event['difference']['first_deviation']=event['difference']['first_deviation'] or stage
        audit=status""")
s=s.replace("            data['ticket']=", """            data['contract']=getattr(self,'contracts',{}).get(node)
            data['difference']=history[-1].get('difference') if history else None
            data['ticket']=""")
compile(s,'task_evaluator.py','exec')
(C/'task_evaluator.py').write_text(s)
p=Path('dualloop/rgb_scheduler.py')
s=p.read_text()
if 'judge.bind(' not in s:
 s=s.replace("        record['evaluations']=judge.log","        record['expectations']=judge.bind(record['graph'],obs)\n        record['evaluations']=judge.log")
 compile(s,str(p),'exec')
 tmp=p.with_suffix('.evtmp');tmp.write_text(s);tmp.replace(p)
p=C/'reviewer.py';s=p.read_text().replace("    if images:payload", """    for field in ('contract','difference'):
        if data_field:=x.get(field):payload[field]=data_field
    if images:payload""")
s=s.replace("('goal','node','reason','history')","('goal','node','reason','history','difference') if k in data")
p.write_text(s)
