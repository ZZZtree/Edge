from CrowdDesk import *
import time
app=W.QApplication([]);w=Lab()
print(w.vision.count(),w.vision.currentText(),flush=True)
w.seed.setValue(277); w.policy.setCurrentIndex(1);w.vision.setCurrentIndex(3)
w.start()
while w.job:
    app.processEvents()
    time.sleep(.02)
print(w.logs.toPlainText(),w.status.text(),flush=True)
w.close()
if hasattr(Trial,'svc'):
    svc=Trial.svc
    try:
        import numpy as np
        f=svc.last
        j=max(range(3),key=lambda j:np.count_nonzero(f.masks[j]))
        for k in range(6):
            for reuse in ([0,1] if k%2 else [1,0]):
                svc.cache.clear()
                t=time.monotonic();c=svc.calls
                for _ in range(3):
                    if not reuse:svc.cache.clear()
                    y=svc.request(f,j)
                print('replay',reuse,svc.calls-c,round(1000*(time.monotonic()-t),2),y['xyz'],flush=True)
    finally:svc.queue.close()
