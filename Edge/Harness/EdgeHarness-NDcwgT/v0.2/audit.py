"""Check runtime accounting against the trace before reporting a speedup."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from report import read
from verify import verify

def audit(folder):
    cfg = dict(line.split('=', 1) for line in (folder/'config.txt').read_text().splitlines())
    data=folder/'requests.csv'
    verify(data,cfg['MODES'],int(cfg['ROUNDS']),int(cfg['GAP']))
    rows=[r for r in read(data) if r['mode']!='solo']
    by_trial=defaultdict(list)
    by_output=defaultdict(set)
    for r in rows:
        by_trial[r['trial']].append(r)
        by_output[r['task']].add((r['output'],r['checksum']))
    with (folder/'requests.csv.runtime.csv').open(newline='') as f:
        info=list(csv.DictReader(f))
    expected={k for k,v in by_trial.items() if v[0]['mode'] in ('queued','harness')}
    assert len(info)==len(expected) and {i['trial'] for i in info}==expected
    for i in info:
        a=by_trial[i['trial']]
        assert i['mode']==a[0]['mode']
        assert int(i['completed'])==int(i['submitted'])==len(a)
        assert not any(int(i[k]) for k in ('expired','cancelled','failed','rejected','final_reserved_bytes'))
        assert 0<int(i['peak_accounted_bytes'])<=int(cfg['BUDGET_MIB'])*2**20
        assert 0<int(i['high_water'])<=int(cfg['CAPACITY'])
        misses=sum(r['lat']>{'vision':33,'policy':20}.get(r['task'],float('inf')) for r in a)
        assert int(i['misses'])==misses,(i,misses)
        if i['mode']=='queued':
            assert int(i['stalls'])==0
    print('Matched requests:',len(rows),dict(Counter(r['mode'] for r in rows)))
    print('Verified dispatched tasks:',sum(int(i['submitted']) for i in info))
    print('Distinct outputs or sampled checksums:',{k:len(v) for k,v in by_output.items()})
    print('PASS: trial counts, soft deadlines, ledger, capacity and final releases.')
if __name__=='__main__':
    audit(Path(sys.argv[1]))
