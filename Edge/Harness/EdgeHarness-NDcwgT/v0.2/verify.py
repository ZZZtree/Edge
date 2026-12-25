"""Regression checks for the bundled 4-model experiment or another matched run."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from report import read

def verify(path, modes, rounds, gap):
    duration=gap*rounds
    streams={'policy': list(range(0,duration,20)), 'vision':list(range(0,duration,33)),
             'asr':list(range(60,duration,gap)), 'llm':list(range(100,duration,gap))}
    codes=dict(d='direct',c='chunk',h='harness',q='queued')
    actual=defaultdict(list)
    outputs=defaultdict(Counter)
    for r in read(path):
        t=int(r['trial'])
        if not t:
            continue
        assert r['mode']==codes[modes[t-1]]
        k=r['task']
        assert int(r['id'])==len(actual[t,k])
        actual[t,k].append(r['release_ms'])
        if k=='llm':
            assert len(r['output'].split(':'))==16
            assert 0<r['first_ms']<=r['end_ms']-r['start_ms']
        if k=='asr':
            assert r['output'].strip()
        outputs[k][r['output'] or r['checksum']]+=1
    assert len(actual)==len(modes)*4
    for t in range(1,len(modes)+1):
        for k in streams:
            assert actual[t,k]==streams[k],(t,k,len(actual[t,k]))
    for k,x in outputs.items():
        print(k,'count',sum(x.values()),'distinct',len(x),'most common',x.most_common(1))
    print('PASS: complete ordered request IDs, expected releases, finite timing and output length.')
if __name__=='__main__':
    args=sys.argv[1:]
    if len(args)!=4:
        raise SystemExit('python3 verify.py requests.csv dcqhchdqqdhchqcd 2 3000')
    verify(Path(args[0]),args[1],int(args[2]),int(args[3]))
