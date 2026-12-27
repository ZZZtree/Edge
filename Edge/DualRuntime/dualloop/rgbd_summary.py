"""Offline, simulation truth for scoring only."""
from pathlib import Path
import csv,json,statistics
root=Path(__file__).resolve().parent/'dual_data'
def rows(idx):
    return [json.loads(s) for s in (root/f'eye{idx}'/'records.jsonl').read_text().splitlines()]
def summarize():
    with (root/'vision.csv').open('w') as out:
        w=csv.writer(out)
        w.writerow('batch seed pitch yaw roll external_yaw_bias cameras left_mm right_mm lift reason'.split())
        for i in range(1,11):
            for r in rows(i):
                w.writerow([i,r['seed'],r.get('pitch',r.get('angle')),r.get('yaw',0),r.get('roll',0),r.get('bias',0),3 if r.get('three',True) else 1,*r.get('error_mm',['','']),r.get('ok',r.get('lift')),r.get('reason','')])
    before=rows(2)
    after=rows(8)
    assert len(before)==len(after)==48
    for i,records in [(2,before),(8,after)]:
        for angle in [90,30,45,60]:
            for three in (False,True):
                group=[x for x in records if x['angle']==angle and x['three']==three]
                e=[v for x in group for v in x.get('error_mm',[])]
                print(i,angle,three,len(e),round(statistics.mean(e),3) if e else None,sum(x.get('ok')==True for x in group))
    print('same XY / family',sum(all(a['xy']==b['xy'] and a['flat']==b['flat'] for a,b in zip(x['measure'],y['measure'])) for x,y in zip(before,after) if 'measure' in y and 'measure'in x))
    for i in [5,6]:
        pairs=list(zip(rows(i),rows(i+4)))
        assert len(pairs)==12
        print(i,'noise recheck identical',sum(x.get('obs')==y.get('obs') and x.get('error_mm')==y.get('error_mm') and (not x['bias'] or x.get('reason')==y.get('reason')) for x,y in pairs))
    for i in [3,4,5,6]:
        cases=rows(i)
        plain=[r for r in cases if not r['bias']]
        assert len(plain)==6 and len(cases)==12
        print(i,'blocked',sum('reason' in r for r in cases if r['bias']),'lifts',sum('lift'in r for r in plain),'mean mm',statistics.mean(e for r in plain for e in r.get('error_mm',[])))
if __name__=='__main__':summarize()
