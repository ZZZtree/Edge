from pathlib import Path
import os
C=Path(os.environ['C'])
p=Path('dualloop/tidy_gui.py')
s=(C/'orig_gui.py').read_text()
s=s.replace('        r=task(path,seed,span,',"""        evaluator=None
        if os.getenv('EDGE_TASK_EVALUATOR')=='1':
            from harness_trials.evaluate4.task_evaluator import Monitor
            from pathlib import Path as DiskPath
            root=DiskPath(__file__).resolve().parents[1]/'harness_trials'/'evaluate4'
            evaluator=Monitor(root/'outbox',path.name,text,root/'weights.json')
        r=task(path,seed,span,""").replace('object_reads=refs)','object_reads=refs,evaluator=evaluator)').replace("dict(STAGES,approach=","dict(STAGES,verify='结果复核',approach=")
compile(s,str(p),'exec')
if p.read_text() not in (s,(C/'orig_gui.py').read_text()):raise RuntimeError('source changed')
tmp=p.with_suffix('.evtmp');tmp.write_text(s);tmp.replace(p)
