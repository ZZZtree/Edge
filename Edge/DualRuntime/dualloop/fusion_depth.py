"""Train-only diagnostic. Never mixed with the locked eight-proposal comparison."""
from .fusion_sim import DATA,trial,make,cv2,sys,json
from concurrent.futures import ProcessPoolExecutor
def probe(seed):
    cv2.setNumThreads(1)
    w,o=make(seed)
    actions=[(0,0,z,0) for z in (-9,-13,-17)]
    results=[trial(w,o,a) for a in actions]
    (DATA/'fusion_depth'/f'{seed}.json').write_text(json.dumps(dict(obs=vars(o),actions=actions,results=results)))
    print(seed,round(o.diameter,2),[a['label'] for a in results],flush=True)
if __name__=='__main__':
    (DATA/'fusion_depth').mkdir(exist_ok=True)
    ids=[s for s in range(13000,13070) if not any(a['ok'] for a in json.loads((DATA/'fusion_v1'/f'{s}.json').read_text())['results'])][:12]
    with ProcessPoolExecutor(2) as pool:list(pool.map(probe,ids))
