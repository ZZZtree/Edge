from cup_sim import Sim,np,time
import threading,json
from pathlib import Path
s=Sim()
try:
    evt=s.halt=threading.Event()
    rows=[]
    real=s.w.step
    for i in range(24):
        start=threading.Event()
        def one():
            start.set()
            real()
        s.w.step=one
        evt.clear();log=[]
        def interrupt():
            if not start.wait(1):return
            time.sleep(.0002*(i%5))
            evt.set()
            log.extend([time.monotonic(),s.w.ticks])
        th=threading.Thread(target=interrupt)
        th.start()
        s.move([435,-430,-25],1)
        end=time.monotonic();th.join()
        if log and end>=log[0]:
            delta=s.w.ticks-log[1]
            rows.append([round((end-log[0])*1000,4),delta])
            assert delta<=1
        q=s.w.cmd.copy()
        ticks=s.w.ticks
        s.move([450,-410,-25],1)
        assert ticks==s.w.ticks and np.array_equal(s.w.cmd,q)
    print('halt',len(rows),np.percentile(rows,[50,95,100],axis=0))
    (Path(__file__).parent/'halt.json').write_text(json.dumps(rows))
finally:s.close()
