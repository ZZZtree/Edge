"""Positive control for executor only. Never imported into model runs."""
from skills import Robot
import multiprocessing as mp
def test(x):
 layout,a,b=x
 s=Robot(layout)
 try:
    for op in [f'goto_{a}','down','close','up',f'goto_{b}','down','open','up']:
        result=s.tool(op)
        if result!='ok':
            print(x,op,result,flush=True)
            return
    print(x,s.observe_end(),flush=True)
 finally:s.cam.close()
if __name__=='__main__':
 with mp.get_context('spawn').Pool(3) as pool:pool.map(test,[((None,2,0,1),3,2),((2,1,0,None),2,3),((None,0,2,1),3,1)])
