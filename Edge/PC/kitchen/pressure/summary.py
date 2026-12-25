import csv,json,zipfile,numpy as np
from pathlib import Path
def load(file):return [json.loads(s) for s in Path(file+'.jsonl').read_text(encoding='utf8').splitlines()]
def avg(xs):return round(float(np.mean(xs)),3)
def p99(xs):return round(float(np.percentile(xs,99)),2)
def stats(records):
 assert ''.join(r['mode'] for r in records)=='ABCDDCBA'
 out={}
 for mode in 'ABCD':
  rs=[r for r in records if r['mode']==mode]
  for r in rs:
   assert len(r['ctrl'])==300 and len(r['voice'])==3 and len(r['plans'])==4 and len(r['delay'])==450
   assert r['stats']['granted']==r['stats']['returned'] and r['stats']['live']==0
   assert r['stats']['completed']==(307+len(r['ages']) if mode in 'BC' else 0)
   assert r['rejected']==0 if mode in 'CD' else r['rejected']+len(r['ages'])==900
   assert len(set((i,j) for i,j,_ in r['ages']))==len(r['ages'])
  def flat(k):return [v for r in rs for v in r[k]]
  age=[z[2] for z in flat('ages')]
  assert len(set(z[0] for z in flat('voice')))==1
  out[mode]=dict(processed=len(age),fresh=sum(v<=40 for v in age),miss=sum(v>40 for v in age),lost=1800-len(age),p99=p99(age),service=p99(flat('frames')),lag=p99(flat('delay')),ctrl=p99(flat('controls')),deadline=p99(flat('ctrl')),late=sum(v>10 for v in flat('ctrl')),plan=avg([m['ms'] for m in flat('plans')]),first=avg([m['ttft'] for m in flat('plans')]),asr=avg([m[1]*1000 for m in flat('voice')]),wall=avg([z['elapsed'] for z in rs]),cpu=avg([z['cpu'] for z in rs]),gpu=avg([m[2] for m in flat('monitor')]),rss=avg([max(m[0] for m in r['monitor']) for r in rs]),queue=max(r['peak'] for r in rs),each=[sum(a[2]<=40 for a in r['ages']) for r in rs])
 return out
old=stats(load('pressure_legacy'));new=stats(load('pressure_runs'))
for k,v in new.items():print(k,v)
print('old C',old['C'])

mem={r['tag']:r for r in load('memory_live')}
for t,r in mem.items():print(t,r['ms'],round(r['rss']),r['context'],r['events'].get('refused'))
assert mem['shed']['events']['refused']==20
with open('allocation.csv') as f:data=list(csv.DictReader(f))
assert len(data)==4320
alloc=[]
for n in [1,4]:
 for name in ['heap','pinned','device']:
  values=[]
  for on in [0,1]:
   rows=[r for r in data if int(r['threads'])==n and r['kind']==name and int(r['pooled'])==on]
   assert len(rows)==n*24*6
   values.append(avg([float(r['wall_ms'])+float(r['setup_ms']) for r in rows]))
  alloc.append((n,name,*values,round(100*(1-values[1]/values[0]),1)))
print(alloc)
labels={'A':'直连 + FIFO','B':'Runtime + FIFO','C':'Runtime + 最新帧','D':'直连 + 最新帧'}
lines=['# Orin 三模型极端负载实测','',
'同样采用最新帧时，Runtime 将 40 ms 内交付的视觉结果从 738 增加到 900，增加 22.0%。控制超期从 63 次升到 135 次。若优先保障控制期限，当前不宜默认启用这套并发配置。','',
'## 输入与计时','',
'Qwen3.5-9B Q4_K_M 四条规划，TensorRT YOLOX 双视角，Vosk 对同一段 3.045 秒单声道 PCM 连续识别 3 次，另有 MuJoCo 保持姿态控制 300 次。每次 5 个物理子步，按墙钟 100 Hz 尝试发布。千问输出为 CB、AD、D3、A1，未执行搬运。语音使用真实推理，重复解码用于施加 CPU 负载。','',
'每轮双视角各重放初始 MuJoCo 图 450 次，3 秒共 900 个发布时刻。每路每秒 150 次，800×540 RGB，合计原始流量约 371 MiB/s。该压力是定帧回放，并非相机捕获了 900 张不同画面。视觉时延从计划发布时刻算到推理完成，含生产排队。控制超期按计划释放至完成超过 10 ms 计。整轮等待各任务全部结束。','',
'直连组跳过 C++ 调度提交，使用同一实例直接推理；所有组共享相同的已加载模型、固定缓冲区和底层传感器记录。Runtime 组额外使用分块、KV 前缀、任务许可、前台让行等组合。FIFO 队列最多 192 帧，满时拒绝新帧，消费者再次复制到映射输入。最新帧策略采用两路各三槽、覆盖中间帧、只推理新序号。两种路径的复制次数也不同。','',
'## 四组结果','',
'每种配置两轮，顺序 ABCDDCBA。帧和超期数量合计，P99 合并两轮样本计算，其余为均值。未处理帧不进入 P99，故应同时看及时交付量。','',
'| 路径 | 输入 | 已处理 | 40 ms 内 | 已处理超时 | 未处理 | 视觉 P99 ms | 调用 P99 ms |','|---|---:|---:|---:|---:|---:|---:|---:|']
for key in 'ABDC':
 v=new[key]
 lines.append('|'+labels[key]+'|1800|{processed}|{fresh}|{miss}|{lost}|{p99}|{service}|'.format(**v))
lines+=['','| 路径 | 控制超过 10 ms / 600 | 控制调用 P99 ms | 控制到期延迟 P99 ms | 千问首 token ms | 千问完成 ms | 语音 ms | 整轮秒 |','|---|---:|---:|---:|---:|---:|---:|---:|']
for key in 'ABDC':
 lines.append('|'+labels[key]+'|{late}|{ctrl}|{deadline}|{first}|{plan}|{asr}|{wall}|'.format(**new[key]))
lines+=['','控制调用耗时与从原定发布时刻算起的总延迟分别列出。后者包含前面控制步积压。C 组两轮分别交付 454 和 446 个及时结果，D 组为 397 和 341 个。适用场景是允许中间帧被覆盖的在线状态估计，不能把最新帧策略用于要求逐帧留存的记录链路。','',
'## 调度问题与修正','',
'三模型测试扩展把 Vosk 作为后台任务加入原两模型工位。原来三个工作线程中，一个固定给 motor，千问和 Vosk 可以占完其余两个。C 组旧配置两轮只处理 14 帧，其中 2 帧在 40 ms 内完成，视觉 P99 为 1383.24 ms。修正后的三模型测试版使用四个工作线程，后台最多占两个，继续固定控制线程。四组均重新测试。测试版未替换日常双模型 Qt。','',
'## 内存池独立对照','',
'重新运行原工程 runs/ablate_memory。每类配置 6 轮，每线程 24 次，1、4、8 MiB 循环，设备到临时区再返回，工作量一致。下表为平均每轮毫秒，含建池，不含析构及结果校验。正数表示耗时缩短。','',
'| 线程 | 内存 | 非池化 | 池化 | 缩短 |','|---|---|---:|---:|---:|']
for n,name,a,b,pct in alloc:lines.append(f'|{n}|{name}|{a}|{b}|{pct}%|')
lines+=['','## 动态内存与回收','',
'独立进程先载入视觉和语言模型，调整策略保留线使余量约为 2370 MiB，再实际写入 768 MiB 内存。低水位将上下文 1024 缩至 512，KV 从 32 降至 16 MiB，循环状态从 100.5 降至 50.25 MiB。缩容耗时 147.8 ms，恢复约 86.6 ms。常态 3 次平均规划 890.8 ms，缩容后 933.9 ms。','',
'再提高保留水位强制进入拒绝状态，20 次新推理均在准入前被拒绝。回收前后进程 RSS 约 7190 → 870 MiB；恢复后重载并完成首次规划用时 4.15 秒。RSS 是进程驻留量，不能按同一数值解释为可用显存增加。该测试没有耗尽设备物理内存。','',
'## 复现与原始记录','',
'原工程 v2.2-pool 下已有上版受管工位及依赖。在 rc365 放置源码，先构建受管工位，再运行下列命令。每次 pressure.py 会覆盖 pressure_runs.jsonl，重跑前需保留已有记录。旧三线程模式设置环境变量 EH_LEGACY3=1。内存测试独立运行，不与三模型测试重叠。','',
'    bash rc365/pressure_build.sh','    bash v23/env.sh rc365/pressure.py','    bash v23/env.sh rc365/pressure_mem.py','',
'pressure_legacy.jsonl 为旧线程配置，pressure_runs.jsonl 为修正后记录。allocation.csv 为独立分配测试，memory_live.jsonl 和 memory_live.log 为压力日志。summary.py 使用 Python 和 NumPy 复核样本。包不含模型权重和仿真依赖。']
d=Path.home()/'Downloads'
for folder in [Path('.'),d]:(folder/'EdgeHarness-Stress.md').write_text('\n'.join(lines).replace('；','。'),encoding='utf8')
with zipfile.ZipFile(d/'EdgeHarness-Stress.zip','w',8) as z:
 for f in Path('.').iterdir():
  if f.is_file():z.write(f)
assert zipfile.ZipFile(d/'EdgeHarness-Stress.zip').testzip() is None
