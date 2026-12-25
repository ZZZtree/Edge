"""Summarize clock-aligned samples, keeping all accounting domains separate."""
from pathlib import Path
from collections import defaultdict
from statistics import mean
import csv, json, math, sys

def rows(path):
    with path.open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))

def summarize(xs):
    if not xs:
        return dict(n=0,avg=None,p95=None,peak=None,low=None)
    values=sorted(x for t,x,w in xs)
    return dict(n=len(xs),avg=sum(x*w for _,x,w in xs)/sum(w for _,_,w in xs),
                p95=values[math.ceil(.95*len(xs))-1],peak=values[-1],low=values[0])

def report(folder):
    base=Path(folder)
    perf=json.loads((base/'metrics.json').read_text(encoding='utf-8'))
    ledger=rows(base/'ledger.csv')
    datasets={name:rows(base/(name+'.csv')) for name in ('sensors','cuda','nvmap')}
    fields='system_cpu_pct process_cores online hot_cpu_pct gpu_pct gpu_mhz emc_pct emc_mhz rss_mib available_mib ram_mb swap_mb tj_c'.split()
    measures=fields+['process_pct','watts','free_mib','query_us','nvmap_mib']
    group=defaultdict(lambda:defaultdict(list))
    plots=[]
    def window(start,end,mode,trial):
        point=defaultdict(list)
        def add(key,t,value,weight=1):
            if math.isfinite(value) and value>=0:
                group[mode][key].append((t,value,weight))
                point[key].append([round(t-start,3),round(value,3)])
        for name,data in datasets.items():
            for row in data:
                t=float(row['time'])
                if not start<=t<end:continue
                if name=='cuda':
                    if int(row['status']):raise ValueError('CUDA sample error')
                    if not 0<int(row['free_bytes'])<=int(row['total_bytes']):raise ValueError('CUDA size')
                    add('free_mib',t,float(row['free_bytes'])/2**20)
                    add('query_us',t,float(row['query_us']))
                elif name=='nvmap':
                    add('nvmap_mib',t,float(row['nvmap_mib']))
                else:
                    dt=float(row['dt_s'])
                    if dt<=0:raise ValueError('clock')
                    if t-dt<start:continue  # avoid mixing adjacent modes
                    for k in fields:
                        add(k,t,float(row[k]),dt)
                    if float(row['online'])>0:
                        add('process_pct',t,100*float(row['process_cores'])/float(row['online']),dt)
                    rails=[float(row[k]) for k in ('gpu_soc_w','cpu_cv_w','sys_5v_w')]
                    if min(rails)>=0:add('watts',t,sum(rails),dt)
        if mode!='startup':
            for k in ('system_cpu_pct','gpu_pct','process_cores','rss_mib','free_mib'):
                readings=point[k]
                times=[0]+[t for t,_ in readings]+[end-start]
                if not readings or max(b-a for a,b in zip(times,times[1:]))>1.0:
                    raise ValueError(f'coverage gap: {trial} {k}')
        plots.append(dict(mode=mode,trial=trial,seconds=end-start,series=point))

    start=float(ledger[0]['mono_start'])
    first=min(float(ds[0]['time']) for ds in datasets.values() if ds)
    window(first-0.25,start,'startup',0)
    for l in ledger:
        start=float(l['mono_start'])
        window(start,start+float(l['duration_ms'])/1000,l['mode'],int(l['trial']))
    result={}
    for m,g in group.items():
        stats={k:summarize(g[k]) for k in measures}
        result[m]=stats
        if m=='startup':continue
        if stats['gpu_pct']['peak']>100 or stats['system_cpu_pct']['peak']>100.001:
            raise ValueError('out of range')
        print(m, ' '.join('%s=%.2f'%(k,stats[k][how]) if stats[k][how]!=None else k+'=NA' for k,how in
            [('system_cpu_pct','avg'),('process_cores','avg'),('gpu_pct','avg'),('rss_mib','peak'),
             ('nvmap_mib','peak'),('free_mib','low'),('ram_mb','peak'),('emc_pct','avg')]))
    (base/'resource_metrics.json').write_text(json.dumps(result,indent=2))
    with (base/'resource_metrics.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['mode','counter','samples','mean','p95','peak','minimum'])
        for m,stats in result.items():
            for name,v in stats.items():
                writer.writerow([m,name,v['n'],v['avg'],v['p95'],v['peak'],v['low']])
    tpl=Path(__file__).with_name('report.html')
    if tpl.exists():
        payload=json.dumps([result,perf,plots],ensure_ascii=False,separators=(',',':'),allow_nan=False)
        (base/'resources.html').write_text(tpl.read_text(encoding='utf-8').replace('/*DATA*/',payload),encoding='utf-8')
    return result

if __name__=='__main__':
    report(sys.argv[1])
