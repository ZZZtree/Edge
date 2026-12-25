from pathlib import Path
import sys,json,csv,statistics as st,math
def pct(v,p):
 if not v:return None
 a=sorted(v);i=(len(a)-1)*p/100;k=int(i)
 return round(a[k]+(i-k)*(a[min(len(a)-1,k+1)]-a[k]),3)
def avg(v):return round(st.mean(v),3) if v else None
def save(f,rows):
 with open(f,'w',encoding='utf-8-sig',newline='') as s:
  w=csv.DictWriter(s,list(rows[0]));w.writeheader();w.writerows(rows)
def run(d):
 load=lambda f:[json.loads(l) for l in (d/f).read_text(encoding='utf8').splitlines()]
 rows=load('trials.jsonl');ev=load('events.jsonl')
 data=[r for r in rows if 'mode' in r]
 old=0;summary=[];pairs=[];flags=[]
 moving='xs' in data[0]
 entry='move' if moving else ('expand' if len(data)>6 else 'trial')
 assert len(data)=={'trial':6,'expand':24,'move':28}[entry],'incomplete run'
 assert any(r['run_id']=='faults' and r['ok'] for r in rows)
 assert all(r['output']=='二号包裹→收纳槽' for r in rows if 'ms' in r)
 for r in data:
  e=[x for x in ev if x['run_id']==r['run_id']]
  commits=[x for x in e if x['event']=='commit']
  old+=sum(x['revision']!=1+bool(r['change']) or x['result']!='二号包裹→收纳槽' for x in commits)
  assert len(commits)<=1 and (not r['ok'] or len(commits)==1)
  for x in commits:
   assert x['ts_ns']<x['deadline_ns']
   assert x['scene_epoch']==0
  for x in e:
   if x['event']=='enqueue':
    obj=[z for z in e if z.get('request_id')==x['request_id']]
    assert sum(z['event']=='release_buffer' for z in obj)==1
    t={z['event']:z['ts_ns'] for z in obj}
    assert t['enqueue']<=t['start']<=t['device_done']<=t['release_buffer']
    if 'cancel_ack' in t:assert t['cancel_requested']<=t['cancel_ack']<=t['device_done']
    if 'cancel_requested' in t:assert 'commit' not in t and 'ready' not in t
    if moving and x['priority']==0:
     assert t['start']<next(z['ts_ns'] for z in e if z['event']=='return_end')
  if r['change'] and r['mode'] in ('C','D'):
   r['actual_change_ms']=(next(z['ts_ns'] for z in e if z['event']=='replace')-next(z['ts_ns'] for z in e if z['event']=='release'))/1e6
  r['jitter']=[a-b for a,b in zip(r['lag'],r['step'])]
  r['initial']=r['lag'][:50]
  r['wait_phase']=r['lag'][50:-246]
  r['grasp']=r['lag'][-246:] if r['ok'] else []
  if commits:
   rid=commits[0]['request_id']
   t={z['event']:z['ts_ns'] for z in e if z.get('request_id')==rid}
   r['queue']=(t['start']-t['enqueue'])/1e6
   r['inference']=(t['device_done']-t['start'])/1e6
   r['first']=(t['first_token']-t['start'])/1e6
   r['submit_delay']=(t['commit']-t['ready'])/1e6
  assert all(x['event']!='device_done' or not x['error'] for x in e)
  if r['ack'] is not None:assert r['remaining']>=r['ack']>=0
 groups={}
 for r in data:groups.setdefault(r['mode']+('改令' if r['change'] else '不改令'),[]).append(r)
 lines=['# EdgeHarness 4.0 单候选闭环实验','', '独立实验库 libeh41.so，Orin 本地 Managed、Qwen3.5-9B Q4_K_M、mode 2、MuJoCo 3.3.7。无 HTTP 或 PC 执行依赖。控制为 100 Hz，单次 5 个 2 ms 物理子步。仿真时钟在推理期间持续前进。','',
 '固定任务为传送带二号包裹进入收纳槽。传送带在运行，夹爪在等待区保持张开，500 ms 后允许提交。C、D 提前规划一个候选，改令时从一号或三号改为二号。C 等旧计算结束再丢弃，D 在已同步的预填充和解码边界检查取消令牌。B 在放行后才规划，N 在 B 上打开取消开关，改令时没有在途请求。只有通过版本、状态和目标检查后才可执行固定抓取轨迹。使用仿真位置真值，不是官方 RUABench 测试。','',
 '|组别|物理通过|等待均值 ms|总耗时均值 ms|改令至计划 P95 ms|控制 P99 ms|超期次数 / 总数|剔除首秒 P99 ms|剔除首秒超期|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 if moving:lines[4]=lines[4].replace('夹爪在等待区保持张开','张开的夹爪沿 X 轴回程约 24 cm')
 for label,rs in groups.items():
  res=dict(group=label,n=len(rs),passed=sum(r['ok'] for r in rs),fresh200=sum(r['ok'] and r['wait']<=200 for r in rs),fps=None,throughput=round(sum(r['ok'] for r in rs)*1000/sum(r['wall'] for r in rs),3))
  for k in ('wall','wait','replan','ack','remaining','lag','steady','step','jitter','initial','wait_phase','grasp','queue','inference','first','submit_delay'):
   vals=[v for r in rs for v in (r[k] if type(r.get(k))==list else [r.get(k)]) if v!=None]
   res[k+'_avg']=avg(vals)
   for p in [50,95,99,100]:res[k+str(p)]=pct(vals,p)
   if k in ('lag','steady'):
    res[k+'_n']=len(vals);res[k+'_late']=sum(t>10 for t in vals)
  summary.append(res)
  lines.append('|{group}|{passed}/{n}|{wait_avg}|{wall_avg}|{replan95}|{lag99}|{lag_late}/{lag_n}|{steady99}|{steady_late}/{steady_n}|'.format(**res).replace('None','—'))
 assert old==0
 lines.extend(['',f'过期或旧目标动作提交 {old}。全程以单调时钟计时。等待从计划放行时刻算起，整局从传送带任务开始到物理复核结束，控制超期从计划释放算至步进结束，超过 10 ms 计一次。稳态从第 101 个控制步开始。没有相机输入，帧率及跳帧不适用。',''])
 by={r['group']:r for r in summary}
 if 'C改令' in by:
  a,b=by['C改令'],by['D改令']
  for c in groups['C改令']:
   t=next(r for r in groups['D改令'] if r['run_id'][1:]==c['run_id'][1:])
   pairs.append(dict(seed=c['run_id'].split('-')[1],change_tick=c['change'],C_change_ms=c['actual_change_ms'],D_change_ms=t['actual_change_ms'],C_ms=c['replan'],D_ms=t['replan'],saved_ms=c['replan']-t['replan'],ack_ms=t['ack'],C_old_ms=c['remaining'],D_old_ms=t['remaining'],C_wall=c['wall'],D_wall=t['wall']))
  save(d/'pairs.csv',pairs)
  lines+=[f"改令 P95 降低 {100*(1-b['replan95']/a['replan95']):.1f}%，整局均值降低 {100*(1-b['wall_avg']/a['wall_avg']):.1f}%。{sum(v['saved_ms']>0 for v in pairs)}/{len(pairs)} 对更快。旧请求剩余时间均值 {a['remaining_avg']} → {b['remaining_avg']} ms。后端确认取消 P50 / P95 为 {b['ack50']} / {b['ack95']} ms。从放行起 200 ms 内计划就绪且物理通过的 D 组有 {b['fresh200']}/{b['n']}。",'']
  if b['lag99']>a['lag99'] or b['steady99']>a['steady99'] or b['lag_late']/b['lag_n']>a['lag_late']/a['lag_n']:flags.append('控制尾时延或超期率存在回退')
 cold=rows[0]['ms']
 for name in ['A','B']:
  v=[r['ms'] for r in rows if 'ms' in r and r['run_id'].startswith(name)]
  if name=='A':direct=st.median(v)
  else:adapter=st.median(v)
 lines+=[f'冷启动首次请求 {cold:.1f} ms。固定输入无预测的直调与适配器中位数为 {direct:.1f}、{adapter:.1f} ms，变化 {100*(adapter/direct-1):+.2f}%。冷启动单列，未计入热态结果。','']
 if 'B不改令' in by:
  a,b=by['B不改令'],by['D不改令']
  lines+=[f"未改令时等待均值降低 {100*(1-b['wait_avg']/a['wait_avg']):.1f}%，整局均值降低 {100*(1-b['wall_avg']/a['wall_avg']):.1f}%。",'']
  if b['lag99']>a['lag99'] or b['steady99']>a['steady99'] or b['lag_late']/b['lag_n']>a['lag_late']/a['lag_n']:flags.append('不改令时控制尾时延或超期率存在回退')
 if adapter>direct*1.02:flags.append('接口开销样本超过 2% 门槛')
 resources=list(csv.DictReader((d/'resources.csv').open()))
 lines+=[f"进程 RSS 峰值 {max(float(z['rss_mib']) for z in resources):.1f} MiB。系统最小可用内存 {min(float(z['available_mib']) for z in resources):.1f} MiB，进程 CPU 峰值 {max(float(z['cpu_cores']) for z in resources):.2f} 核，GPU 负载采样峰值 {max([float(z['gpu_pct']) for z in resources if z['gpu_pct']] or [None])}%。未采集能耗、EMC 与温度，原始表留空。计时包含软件调度抖动。仅在本场景验证，未测视觉竞争、语音、持续策略生成或真实机械臂。",'','保留实验开关，未合入 Qt。'+ '。'.join(flags),'','复跑时从 v2.2-pool 执行 bash rc365/loop41/build.sh，然后 bash v23/env.sh rc365/loop41/'+entry+'.py runs/新目录。原始 Qt 入口 bash rc365/launch40.sh 无需变更。']
 save(d/'summary.csv',summary)
 (d/'report.md').write_text('\n'.join(lines),encoding='utf8')
 print(d,flags)
if __name__=='__main__':
 for v in sys.argv[1:]:run(Path(v))

