"""Post-hoc validation of dependency order and matched outcomes."""
import json,csv,sys,statistics
from pathlib import Path
base=Path(__file__).parent/'dual_data'/sys.argv[1]
items=[]
for f in sorted(base.glob('*/audit.json')):
    a=json.loads(f.read_text());r=json.loads((f.parent/'result.json').read_text())
    done=set()
    for e in r['reschedule']:
        if e['event']!='commit':continue
        hands=set()
        for k in e['batch']:
            assert set(r['graph'][k])<=done and k not in done
            resources=set('LR') if k.startswith('t') else set('LR'[int(k[-1])])
            assert hands.isdisjoint(resources)
            hands.update(resources)
        done=set(e['done'])
    labels=[e['label'] for e in r['events']]
    if a['error']=='unverified landing t0' and 't1_table' in labels:assert labels.index('t1_table')<labels.index('t0_table')
    if a['fault']=='persistent':assert 't0_table' not in labels
    a['commits']=len(done)
    a['both_rods']=all(a['scores'][k] for k in ('t0','t1'))
    a['full']=a['items']==10 and not a['error']
    a['discarded']=sum(e['event']=='discard_stale' for e in r['engine'])
    items.append(a)
if items:
    with (base/'ten.csv').open('w') as out:
        w=csv.DictWriter(out,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
for f in ('normal','occluded','persistent'):
    for m in (0,2,1):
        group=[r for r in items if r['dynamic']==m and r['fault']==f]
        if group:print(f,m,[r['items'] for r in group],sum(r['full'] for r in group),round(statistics.mean(r['sim'] for r in group),2),[r['error'] for r in group])
