"""Audit a run before reporting it. Standard library only."""
from pathlib import Path
import csv, json, math, sys
from statistics import mean
from collections import defaultdict

NAMES = dict(b='直接整段', c='直接分块', d='队列整段', f='队列分块', a='自适应', g='计算图',
             l='跳过中间回传', k='前缀缓存', x='全部开启', t='计算图＋缓存')
def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def read(file):
    with file.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))

def percentile(vals, p=.99):
    return sorted(vals)[math.ceil(len(vals)*p)-1]

def avg(v):
    return mean(v) if v else None

def analyze(root):
    root = Path(root)
    modes, rounds, gap = (root/'load.txt').read_text().split()
    rounds, gap = int(rounds), int(gap)
    ledger = read(root/'ledger.csv')
    requests = read(root/'requests.csv')
    sensor = read(root/'sensors.csv')
    resource = dict(line.split('=') for line in (root/'resources.txt').read_text().splitlines())
    require(resource['snapshot_allocations'] == resource['snapshot_releases'], 'unbalanced snapshots')
    require(''.join(r['mode'] for r in ledger) == modes, 'incomplete run')
    bytrial = defaultdict(list)
    for r in requests:
        bytrial[int(r['trial'])].append(r)
    require(len(bytrial)==len(ledger), 'orphan rows')
    metrics, signatures, trace = {}, {}, []
    for j, tally in enumerate(ledger, 1):
        m = tally['mode']
        data = bytrial[j]
        require(int(tally['trial']) == j and len(data) == int(tally['submitted']) ==
                int(tally['completed']) and int(tally['reserved']) == 0, 'ledger')
        require(sum(int(r['miss']) for r in data) == int(tally['missed']), 'miss ledger')
        expected = {(task, i, t) for task, offset, step in
                    [('g1',0,20), ('yolox',0,33), ('vosk',60,gap), ('qwen',100,gap)]
                    for i, t in enumerate(range(offset, rounds*gap, step))}
        require(len(expected)==len(data) and
                expected == {(r['task'],int(r['id']),int(r['release'])) for r in data}, 'arrivals')
        group = metrics.setdefault(m, defaultdict(list))
        start, dur = float(tally['mono_start']), float(tally['duration_ms'])/1000
        powers = []
        for s in sensor:
            if start <= float(s['time']) < start+dur:
                rails = [float(s[n]) for n in ('gpu_soc_w','cpu_cv_w','sys_5v_w')]
                if min(rails)>=0:
                    powers.append(sum(rails))
                for n in ('tj_c','emc_pct','ram_mb','gpu_pct'):
                    if float(s[n]) >= 0:
                        group[n].append(float(s[n]))
        group['power'] += powers
        if powers:
            group['energy'].append(mean(powers)*dur/rounds)
        group['duration'].append(dur)
        for r in data:
            task = r['task']
            rel, begin, end = map(float,(r['release'],r['start'],r['end']))
            latency = end-rel
            require(r['mode']==m and rel<=begin<=end and end<=dur*1000+.001, 'timestamp')
            deadline = {'g1':20,'yolox':33}.get(task,math.inf)
            require((latency>deadline)==bool(int(r['miss'])) or abs(latency-deadline)<.00001,'miss')
            group[task].append(latency)
            group[task+'_miss'].append(int(r['miss']))
            key = (task, r['id'])
            value = r['output'] if r['output'] else r['checksum']
            require(value and math.isfinite(float(r['checksum'])), 'invalid output')
            if signatures.setdefault(key,value) != value:
                group[task+'_diff'].append([j, r['id']])
            if task=='qwen':
                first = float(r['first'])
                ttft = begin-rel+first
                require(0<first<end-begin and len(value.split(':'))==16, 'generation length')
                if m not in 'bd':
                    require(32*int(r['blocks32'])+64*int(r['blocks64'])+int(r['reused'])==512,'prompt')
                group['hit' if int(r['reused']) else 'cold'].append(ttft)
                group['ttft'].append(ttft)
                group['decode'].append(end-begin-first)
                for k in ('blocks32','blocks64','skips','throttles','emc_reads','wait_ms','cache_ms'):
                    group[k].append(float(r[k]))
            trace.append(dict(name=task,cat=m,ph='X',pid=j,tid=task,ts=round(begin*1000),
                              dur=round((end-begin)*1000),args=dict(id=int(r['id']),
                              release_ms=rel,queue_ms=begin-rel,late=int(r['miss']))))
    summary = {}
    for m,g in metrics.items():
        out = dict(name=NAMES[m],trials=len(g['duration']), ttft=avg(g['ttft']), cold=avg(g['cold']),
                   hit=avg(g['hit']), hits=len(g['hit']), tps=15000/avg(g['decode']),
                   voice=avg(g['vosk']), watts=avg(g['power']), joules=avg(g['energy']),
                   emc=avg(g['emc_pct']), temp=max(g['tj_c'],default=None), samples=len(g['power']),
                   ram=max(g['ram_mb'],default=None),seconds=sum(g['duration']))
        for task in ['g1','yolox','vosk','qwen']:
            out[task+'_n'] = len(g[task])
            out[task+'_miss'] = sum(g[task+'_miss'])
            out[task+'_diff'] = g[task+'_diff']
            out[task+'_p99'] = percentile(g[task])
            out[task+'_max'] = max(g[task])
        for k in ('blocks32','blocks64','skips','throttles','emc_reads','wait_ms','cache_ms'):
            out[k] = sum(g[k])
        summary[m] = out
        print(m, ' '.join(f'{out[k]:.2f}' if out[k]!=None else '-' for k in
              ['g1_p99','g1_miss','yolox_p99','yolox_miss','ttft','cold','hit','tps','voice','watts','joules']),
              'differences',sum(len(v) for k,v in out.items() if k.endswith('_diff')))
    (root/'metrics.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    (root/'trace.json').write_text(json.dumps(dict(traceEvents=trace),separators=(',',':')))
    return summary

if __name__=='__main__':
    for folder in sys.argv[1:]:
        print(folder,'G1 P99/late YOLOX P99/late TTFT cold hit tps ASR W J')
        analyze(folder)
