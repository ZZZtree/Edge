"""Use original RGB tidy path, with a per-simulation guard on every physics step."""
from dualloop import tidy, tidy_gui
from eh import BASE
import cv2,numpy as np,os,tempfile
class Interrupted(Exception):pass
def run(worker,n,seed):
    def check():
        if worker.halt.is_set() or worker.isInterruptionRequested():raise Interrupted('整理已中止')
    def brain(req):
        check()
        answer=n.ask('整理',request=req)
        check()
        return answer
    def notify(info):
        check()
        if 'plan' in info:worker.status.emit(info['plan'])
        if 'image' in info:
            img=cv2.imread(info['image'])
            if img is not None:
                views=[cv2.resize(a,(960,600)) for a in np.hsplit(img[:,:,::-1],3)]
                worker.frame=(views,'整理',0,0,0,info.get('caption',''),'RGB')
    orig=tidy.Dual
    class Guarded(orig):
        def step(self):
            check()
            if not worker.tidy_steps:worker.tidy_start=True
            super().step()
            worker.tidy_steps+=1
    tidy.Dual=Guarded
    worker.tidy_steps=0
    try:
        from pathlib import Path
        with tempfile.TemporaryDirectory(dir='/dev/shm') as folder:
            r=tidy_gui.execute(brain,tidy_gui.PROMPT,seed,worker.span,Path(folder),notify,rgb=True)
            check()
            if not worker.tidy_steps:raise RuntimeError('未执行物理步')
            if r.get('error'):return '整理中止 · 未完成最终验收 · '+r['error']
            return '整理完成 %s/6  ·  %s'%(sum(v['ok'] for v in r['verdict'].values()),r.get('error',''))
    finally:tidy.Dual=orig

