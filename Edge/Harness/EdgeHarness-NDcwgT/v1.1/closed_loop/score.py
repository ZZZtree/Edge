"""Score the physics task from logged feedback, independently of the controller."""
import csv, math, json, sys, re
from pathlib import Path
from statistics import mean
from collections import defaultdict

names={'m':'视觉精简','h':'视觉精简 + 图','p':'图 + 精简预填充','w':'分阶段让行','b':'直接 · 整段','c':'直接 · 32','f':'队列 · 32','a':'资源反馈','t':'缓存与计算图','x':'组合','n':'无图对照'}
def read(path):
    with path.open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))
def p99(a):
    return sorted(a)[math.ceil(len(a)*.99)-1]
def need(ok,msg):
    if not ok: raise ValueError(msg)
def numeric(r):
    return {k:float(v) for k,v in r.items()}
def write(path,data):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
def measure(path,acc=None):
    root=Path(path)
    ledger=read(root/'ledger.csv')
    modes,secs=(root/'config.txt').read_text().split()
    need(''.join(l['mode'] for l in ledger)==modes,'truncated ledger')
    log=(root/'runtime.log').read_text(encoding='utf-8',errors='replace')
    need('target 15 dog 16' in log,'intent validation')
    probes={k:[numeric(r) for r in read(root/(k+'.csv'))] for k in ('sensors','cuda','nvmap')}
    trials=[];replays=[];pooled=defaultdict(lambda:defaultdict(list))
    for index,l in enumerate(ledger,1):
        k=l['mode']; d=root/l['trial'];t0=float(l['mono_start']);ms=int(l['duration_ms'])
        need(int(l['trial'])==index and ms==int(secs)*1000,'invalid duration')
        trace=[numeric(r) for r in read(d/'body.csv')]
        need([r['ms'] for r in trace]==list(range(0,ms,10)),'physics trace incomplete')
        need(all(math.isfinite(x) for row in trace for x in row.values()),'invalid body state')
        events=read(d/'events.csv')
        snapshots={key:[r for r in rows if t0<=r['time']<t0+ms/1000] for key,rows in probes.items()}
        def vals(name):return [s[name] for s in snapshots['sensors'] if s[name]>=0]
        def avg(name):
            xs=vals(name)
            return mean(xs) if xs else None
        need(len(vals('gpu_pct'))>=int(secs)*5 and len(snapshots['cuda'])>=int(secs)*3,'sampling gap')
        need(all(x['status']==0 for x in snapshots['cuda']),'CUDA probe')
        need(abs(float(l['wall_ms'])-ms)<80,'physics clock drift')
        def settled(r):
            return abs(1.38-r['x'])<=.15 and abs(r['y'])<=.25 and r['speed']<.10 and r['tilt']<.35 and r['z']>.60
        safe=not(int(l['fallen']) or int(l['collision']))
        stable=0
        for r in reversed(trace):
            if not settled(r):break
            stable+=10
        ok=safe and stable>=500
        end=float(l['x'])
        if k=='n':
            ok=safe and max(abs(r['x']) for r in trace)<.10 and all(r['vx']==0 for r in trace)
        rails=[sum(s[key] for key in ('gpu_soc_w','cpu_cv_w','sys_5v_w')) for s in snapshots['sensors']
               if min(s[key] for key in ('gpu_soc_w','cpu_cv_w','sys_5v_w'))>=0]
        data=dict(trial=index,mode=k,phase=int(l['phase']),offset=float(l['offset']),success=int(ok),
                  fallen=int(l['fallen']),collision=int(l['collision']),final_x=end,final_y=float(l['y']),
                  error_cm=abs(1.38-end)*100 if k!='n' else None,
                  settled_s=(ms-stable)/1000 if ok and k!='n' else None,
                  peak_tilt_deg=max(r['tilt'] for r in trace)*180/math.pi,
                  lag_p99=p99([r['late_ms'] for r in trace]),lag_max=max(r['late_ms'] for r in trace),
                  proc_cores=avg('process_cores'),gpu=avg('gpu_pct'),emc=avg('emc_pct'),
                  rss_mib=max(vals('rss_mib')),watts=mean(rails) if rails else None,
                  nvmap_mib=max([s['nvmap_mib'] for s in snapshots['nvmap'] if s['nvmap_mib']>=0],default=None),
                  cuda_free_mib=min(s['free_bytes'] for s in snapshots['cuda'])/2**20)
        for lane,period,offset in [('motor',20,0),('camera',33,0),('voice',3000,60),('brain',6000,int(l['phase']))]:
            records=[r for r in events if r['lane']==lane]
            planned=list(range(offset,ms,period))
            need(len(records)>0,'empty lane')
            ids=[int(r['id']) for r in records]
            need(len(set(ids))==len(ids) and all(planned[int(r['id'])]==int(r['plan_ms']) for r in records),'arrival')
            skipped=len(planned)-len(records)
            latency=[float(r['end_ms'])-float(r['plan_ms']) for r in records]
            need(min(latency)>=0,'bad timing')
            data[lane+'_p99']=p99(latency)
            data[lane+'_skipped']=skipped
            data[lane+'_late']=sum(v>period for v in latency)
            pooled[k][lane]+=latency
            if lane=='camera':
                data['seen']=sum(int(r['value'])==15 and float(r['score'])>=.30 for r in records)
            if lane=='brain':
                data['ttft']=mean(float(r['value'])+float(r['start_ms'])-float(r['plan_ms']) for r in records)
                data['blocks32']=sum(int(r['score']) for r in records)
                data['blocks64']=sum(int(r['range']) for r in records)
            if lane=='voice':data['repeat_matches']=sum(int(r['value']) for r in records)
        text=(d/'responses.txt').read_text()
        data['throttles']=sum(map(int,re.findall(r'power_waits=(\d+)',text)))
        data['emc_reads']=sum(map(int,re.findall(r'emc_reads=(\d+)',text)))
        for key in ('action_age_ms','vision_age_ms'):
            values=[r[key] for r in trace if r[key]>=0]
            pooled[k][key]+=values
            data[key+'_p99']=p99(values);data[key+'_max']=max(values)
        trials.append(data)
        coords=[]
        with (d/'joints.csv').open() as f:
            for line in csv.reader(f):
                need(len(line)==91,'joint count')
                coords.append([round(float(x)*1000) for x in line[1:]])
        need(len(coords)==ms//40,'frames')
        fields='ms x y z speed vx score range vision_age_ms action_age_ms tilt'.split()
        motion=[[round(r[f],4) for f in fields] for r in trace]
        sensor=[[round(1000*(s['time']-t0)),s['gpu_pct'],round(s['process_cores'],2),s['emc_pct']] for s in snapshots['sensors']]
        data['batch']=root.name
        replays.append(dict(stats=data,bones=coords,body=motion,resource=sensor))
    if acc is not None:
        acc[0].extend(trials)
        acc[1].extend(replays)
        for mode,series in pooled.items():
            for name,x in series.items():acc[2][mode][name].extend(x)
    return save(root,trials,replays,pooled)

def save(root,trials,replays,pooled):
    summary=[]
    for k,g in pooled.items():
        rows=[r for r in trials if r['mode']==k]
        def av(key):
            values=[r[key] for r in rows if r[key]!=None]
            return mean(values) if values else None
        item=dict(mode=k,trials=len(rows),success=sum(r['success'] for r in rows))
        for f in ('error_cm','settled_s','peak_tilt_deg','ttft','gpu','proc_cores','watts','emc','rss_mib','nvmap_mib','cuda_free_mib'):
            item[f]=av(f)
        for f in ('fallen','collision','motor_skipped','camera_skipped','motor_late','camera_late','blocks32','blocks64','emc_reads','throttles'):
            item[f]=sum(r[f] for r in rows)
        for key in ('motor','camera','vision_age_ms','action_age_ms'):
            item[key+'_p99']=p99(g[key])
        item['camera_mean']=mean(g['camera'])
        summary.append(item)
        print(k,*(f'{key}={item[key]:.2f}' for key in ['success','vision_age_ms_p99','action_age_ms_p99','motor_skipped','camera_skipped','error_cm','settled_s','gpu'] if item[key]!=None))
    order='bcfmhpwatxn'
    summary.sort(key=lambda r:order.index(r['mode']))
    write(root/'scores.csv',trials);write(root/'summary.csv',summary)
    template=Path(__file__).with_name('viewer.html')
    if template.exists():
        obj=json.dumps([names,summary,replays],ensure_ascii=False,allow_nan=False,separators=(',',':'))
        (root/'replay.html').write_text(template.read_text(encoding='utf-8').replace('/*PAYLOAD*/',obj),encoding='utf-8')
    return summary
if __name__=='__main__':
    acc=([],[],defaultdict(lambda:defaultdict(list)))
    for directory in sys.argv[1:]:measure(directory,acc)
    if len(sys.argv)>2:
        folder=Path(sys.argv[1]).parent/'combined'
        folder.mkdir(exist_ok=True)
        save(folder,*acc)
