from .rgb_table import run
from .tidy import DATA
from concurrent.futures import ProcessPoolExecutor
import sys,multiprocessing as mp,cv2
def case(args):
    root,seed,fault,dynamic=args
    cv2.setNumThreads(1)
    r=run(root/f'{seed}-{fault}-{dynamic}',seed,15,'full',fault=fault,dynamic=dynamic)
    print('OUT',seed,fault,dynamic,r.get('error'),r.get('scores'),r.get('reschedule'),flush=True)
if __name__=='__main__':
    root=DATA/sys.argv[1];root.mkdir()
    cases=[(root,s,'occluded',d) for s in (8204,8206,8202) for d in [0,1]]
    cases.extend((root,8204,f,1) for f in ['persistent','black','normal'])
    with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:list(pool.map(case,cases))
