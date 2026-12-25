"""Acceptance checks for this release's three recorded protocols."""
import hashlib
from pathlib import Path
from analysis import read, require
import json

for line in Path('source.sha').read_text().splitlines():
    sha,name=line.split()
    require(sha==hashlib.sha256(Path(name).read_bytes()).hexdigest(),name)
total,late,count=0,0,0
for path in ['compare','pressure','ablation']:
    folder=Path(path)
    rows=read(folder/'requests.csv')
    metrics=json.loads((folder/'metrics.json').read_text(encoding='utf8'))
    log=(folder/'runtime.log').read_text(encoding='utf8',errors='replace')
    if path!='pressure':
        for n in [29,714000]:
            require('Graph verified floats='+str(n) in log,'TRT graph')
    require('restored=384 tokens' in log,'warmup')
    require(len(rows)==len(json.loads((folder/'trace.json').read_text())['traceEvents']),'trace')
    total+=len(rows)
    ref={r['id']:r['output'] for r in rows if r['mode']=='f' and r['task']=='qwen'}
    for m,stat in metrics.items():
        q=[r for r in rows if r['mode']==m and r['task']=='qwen']
        diff=sum(r['output']!=ref[r['id']] for r in q)
        print(path,m,'vs f token-sequence differences',diff,'/',len(q))
        if m in 'cfglkt':
            require(not diff,'fixed-32 token mismatch')
        for k in ['g1_diff','yolox_diff','vosk_diff']:
            require(not stat[k],k)
        if m in 'ktx':
            require(stat['hits']==(0 if path=='pressure' else 4),'cache')
        require(stat['samples']>=100 if path!='pressure' else stat['samples']>=70,'sensor coverage')
        late+=stat['g1_miss']+stat['yolox_miss']
        count+=stat['g1_n']+stat['yolox_n']
    if path=='pressure':
        require(read(folder/'ledger.csv')[-1]['evictions']=='3','evictions')
print('completed',total,'periodic',count,'late',late)
require(total==19440,'size')
