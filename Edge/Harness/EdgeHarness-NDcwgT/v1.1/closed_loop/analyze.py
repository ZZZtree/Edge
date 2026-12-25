"""Score a 6 s run, verify workload, and attribute costs to stages and approximate phases."""
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean, median
import re,sys
from score import read,write,need,p99,measure

def report(root):
    summary=measure(root)
    log=(root/'runtime.log').read_text(encoding='utf-8',errors='replace')
    vocab=re.search(r'Prefill verified 16 tokens, skipped=15 vocab=(\d+)',log)
    trials=read(root/'ledger.csv')
    modes=set(r['mode'] for r in trials)
    if modes&set('mhpw'):
        need(log.count('PACK+TOP1 exact eager+graph VIS')==5,'camera verification')
    if modes&set('pw'): need(vocab,'token verification')
    factors=[Counter((r['phase'],r['offset']) for r in trials if r['mode']==k) for k in modes]
    need(all(x==factors[0] for x in factors),'unbalanced scenes')
    telemetry=read(root/'sensors.csv')
    groups=defaultdict(lambda:defaultdict(list))
    costs=defaultdict(lambda:defaultdict(list))
    board=defaultdict(lambda:defaultdict(list))
    evidence=[]
    for t in trials:
        path=root/t['trial']
        k=t['mode']
        slim=k in 'mhpw'
        need(t['duration_ms']=='6000','expected a single Qwen request')
        response=(path/'responses.txt').read_text().strip()
        opts={key:float(value) for key,value in re.findall(r'(\w+)=([\d.e+-]+)',response)}
        need(len(response.split()[1].split(':'))==16,'generation length')
        need(opts['skipped_logits']==(15 if k in 'pw' else 0),'copy suppression')
        events=read(path/'events.csv')
        b,=[r for r in events if r['lane']=='brain']
        start=float(b['start_ms'])
        first=start+float(b['value'])
        end=float(b['end_ms'])
        need(start<first<end,'brain timing')
        def phase(t):
            if start<=t<first:return 'prefill'
            if first<=t<end:return 'decode'
            return 'outside'
        base=float(t['mono_start'])
        for r in telemetry:
            offset=1000*(float(r['time'])-base)
            if 0<=offset<6000:
                for f in ('emc_pct','emc_mhz','gpu_pct','gpu_mhz','system_cpu_pct','process_cores','tj_c','swap_mb'):
                    val=float(r[f])
                    if val>=0:board[k,phase(offset)][f].append(val)
        costs[k]['wait_ms'].append(opts['wait'])
        costs[k]['brain_ms'].append(end-float(b['plan_ms']))
        costs[k]['post_ttft_ms'].append(end-first)
        costs[k]['saved_logits_bytes'].append(int(opts['skipped_logits'])*4*(int(vocab[1]) if vocab else 0))
        for name in ['prefill_yields','decode_yields','hot_reads','emc_reads']:costs[k][name].append(opts[name])
        frames=0
        for r in events:
            lane=r['lane']
            if lane not in ('motor','camera'):continue
            plan=float(r['plan_ms'])
            finish=float(r['end_ms'])
            groups[k,phase(plan)][lane].append(finish-plan)
            costs[k][lane+'_ms'].append(finish-plan)
            if lane!='camera':continue
            frames+=1
            bounds=[plan]+[float(r[x+'_ms']) for x in ('start','rendered','submitted','received','end')]
            need(bounds==sorted(bounds),'nonmonotonic camera timestamps')
            for key,i,j in zip(['wake','render_pack','upload','runtime','publish'],bounds,bounds[1:]):
                costs[k][key+'_ms'].append(j-i)
        evidence.append(dict(trial=t['trial'],mode=k,phase=t['phase'],frames=frames,
                             brain_start_ms=start,first_est_ms=first,brain_end_ms=end,**opts))
    write(root/'guard.csv',evidence)
    stages=[];phases=[]
    for s in summary:
        k=s['mode']
        c=costs[k]
        row=dict(mode=k,frames=len(c['camera_ms']),explicit_bytes_per_frame=8 if k in 'mhpw' else 7771200,
                 mapped_pixel_bytes=1228800 if k in 'mhpw' else 0)
        row.update({f:round(mean(v),5) for f,v in c.items()})
        for f in ['motor_ms','camera_ms']:
            row[f+'_median']=round(median(c[f]),5)
            row[f+'_p99']=round(p99(c[f]),5)
        stages.append(row)
        for phase_name in ['prefill','decode','outside']:
            q=groups[k,phase_name]
            hw=board[k,phase_name]
            row=dict(mode=k,phase=phase_name,emc_samples=len(hw['emc_pct']))
            for name in ('emc_pct','emc_mhz','gpu_pct','gpu_mhz','system_cpu_pct','process_cores','tj_c','swap_mb'):
                row[name]=round(mean(hw[name]),4) if hw[name] else ''
            for lane,deadline in [('camera',33),('motor',20)]:
                v=q[lane]
                row[lane+'_count']=len(v)
                row[lane+'_mean_ms']=round(mean(v),4) if v else ''
                row[lane+'_p99_ms']=round(p99(v),4) if v else ''
                row[lane+'_late']=sum(t>deadline for t in v)
            phases.append(row)
    write(root/'stages.csv',stages)
    write(root/'phases.csv',phases)
    if (root/'nsys_phases.csv').exists():
        by_mode=defaultdict(list)
        for r in read(root/'nsys_phases.csv'):
            need(float(r['max_gap_ms'])<5,'missing GPU metrics')
            by_mode[r['mode']].append(r)
        output=[]
        for k,rows in by_mode.items():
            count=sum(int(r['samples']) for r in rows)
            need(abs(count-6000)<50,'expected 1 kHz for 6 s')
            output.append(dict(mode=k,samples=count,**{
                key:round(sum(float(r[key])*int(r['samples']) for r in rows)/count,5)
                for key in ['SMs_Active','SM_Issue','Tensor_Active','Async_Copy_Engine_Active','GPU_Active']}))
        write(root/'nsys_summary.csv',output)

if __name__=='__main__':
    for directory in sys.argv[1:]: report(Path(directory))
