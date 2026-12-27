"""Offline evaluator. Physics labels stay in this process and the simulator."""
from pathlib import Path
import json,csv,numpy as np
root=Path(__file__).parent/'dual_data'
def report():
    rows=[]; timings=[]
    for tag in ['sg2','sg3','sg4','sg5','sg6','sg7']:
        path=root/tag/'runs.jsonl'
        if not path.exists():continue
        for r in map(json.loads,path.open()):
            ev={e['stage']:e for e in r['events']}
            if r['policy'] in ('visual','strict','stationary'):
                timings.extend((e['render_ms'],e['vision_ms']) for e in ev.values())
            def obs(s,k):return ev.get(s,{}).get('obs',{}).get(k)
            def diff(a,b):
                x,y=obs(a,'top'),obs(b,'top')
                if None not in (x,y):return round(x-y,2)
            rows.append(dict(run=tag,**{k:r.get(k) for k in ['policy','length','radius','fault','halt','error','release','score']},
                receiver_pixels=obs('grip','rw'),up_mm=diff('probe','grip'),return_mm=diff('probe','back'),alone_delta_mm=diff('alone','back'),
                back_contact=ev.get('back',{}).get('contact'),alone_contact=ev.get('alone',{}).get('contact'),
                first_contact_veto=next((k for k,e in ev.items() if not e['contact']),None),
                continued_after_bad_hold=any(not ev[k]['contact'] for k in ('alone','precarry') if k in ev) and 'carry' in ev,
                false_completion=not (r.get('halt') or r.get('error') or r['score'])))
    with (root/'sight.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print('runs',len(rows),'vision samples',len(timings),'P50/P95 render, vision ms',np.round(np.percentile(timings,[50,95],axis=0),2))
    for r in rows:
        if r['policy'] in ('strict','stationary'): print(r['length'],r['radius'],r['fault'],r['receiver_pixels'],r['halt'] or r['error'] or 'done',r['alone_delta_mm'],r['alone_contact'],r['score'])
    common=[(r['length'],r['radius'],r['fault']) for r in rows if r['policy']=='open']
    # Check equivalence of the final decision on already rendered pre-move frames.
    from .sight_gate import VisualGate
    for tag in ('sg6','sg7'):
        path=root/tag/'runs.jsonl'
        if not path.exists():continue
        for r in map(json.loads,path.open()):
            gate=VisualGate(True,True)
            for e in r['events']:
                gate.camera.read=lambda _:e['obs']
                # Only reconstruct the presence bits, never the simulator's contact labels.
                depth=np.array([int(not (r['fault'] in ('black','wrist') and e['stage']=='grip'))])
                d=gate.observe(e['stage'],((None,depth),)*3)
                if d!=e['state']:
                    print('replay change',tag,r['length'],r['fault'],e['stage'],e['state'],d)
                    assert tag=='sg6' and e['stage']=='carry'
    for p in ('open','physical','visual','strict'):
        batch=[r for r in rows if r['policy']==p and (r['length'],r['radius'],r['fault']) in common]
        print(p,len(batch),'bad carry, false completion',sum(r['continued_after_bad_hold'] for r in batch),sum(r['false_completion'] for r in batch))
if __name__=='__main__':report()
