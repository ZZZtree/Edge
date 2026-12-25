import json,math,statistics,csv
from pathlib import Path
base=Path(__file__).parent
def p(a,r):return round(sorted(a)[math.ceil(len(a)*r)-1],3)
def avg(a):return round(statistics.mean(a),2)
def read(h,m):
 data=[]
 for i in range(3):
  d=json.loads((base/f'run_{i}_{h}_{m}.json').read_text())
  assert d['mode']==m and d['hz']==h and len(d['chains'])==5 and len(d['changes'])==5
  assert d['frames']==d['processed']+d['discard']==5*h
  data.append(d)
 def flat(k):return sum((r[k] for r in data),[])
 def total(k):return sum(r[k] for r in data)
 def mean(k):return avg([r[k] for r in data])
 return dict(hz=h,mode=m,frames=total('frames'),on_time=round(100*sum(t<=1000/h for t in flat('ages'))/total('frames'),2),age99=p(flat('ages'),.99),change95=p(flat('changes'),.95),chain95=p(flat('chains'),.95),drop=total('discard'),stale=total('stale'),cancel=total('cancel'),bg=total('bg'),alloc=total('alloc'),rss=round(mean('rss')/1024,2),jitter=mean('jitter99'),miss=total('miss'),evict=total('evictions'),hits=total('cache_hits'))
rows=[read(h,m) for h in [30,90] for m in range(3)]
print(*rows,sep='\n')
with (base/'summary.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
controls=list(map(json.loads,(base/'control.jsonl').read_text().splitlines()))
assert len(controls)==6
results=[]
for separate in [False,True]:
 g=[r for r in controls if r['separated']==separate]
 results.append((avg([r['p99'] for r in g]),sum(r['miss'] for r in g)))
print(results)
names=['直连基线','基础策略','完整策略']
lines=['# EdgeHarness 模拟负载对照','',
'在 Orin 上实际执行 CUDA 合成负载。输入为 3 路 640×360 RGB、1 kHz 模拟 IMU、每秒一组带改令的连续任务，外加分批后台工作。每档 5 秒，轮换顺序重复 3 次。每个场景有 15 个改令样本，P95 接近最大值。','',
'|Hz|模式|按时率|帧龄 P99 ms|改令 P95 ms|任务链 P95 ms|丢弃 / 总帧组|后台块|进程峰值 RSS 均值 MiB|控制唤醒 P99 均值 ms|超 1 ms 次数|',
'|---|---|---|---|---|---|---|---|---|---|---|']
for r in rows:lines.append('|{hz}|'+names[r['mode']]+'|{on_time}%|{age99}|{change95}|{chain95}|{drop}/{frames}|{bg}|{rss}|{jitter}|{miss}|')
for i,r in enumerate(rows):lines[6+i]=lines[6+i].format(**r)
lines+=['','视觉按时率分母包含丢弃帧，时限为一个采样周期。帧龄从预定采样点到处理完成，仅统计处理帧。改令从预定输入到替代计划可用，链时延含三段各 115 ms 的模拟执行窗口。RSS 包含解释器和驱动映射，不能解释为显存峰值。','',
'## 额外 CPU 干扰测试','',
f'1000 Hz 唤醒探针，3 个持续运算的进程固定在同一个 CPU 上。探针与它们同核时 P99 均值为 {results[0][0]} ms，超期 {results[0][1]}/6000。分核时为 {results[1][0]} ms，超期 {results[1][1]}/6000。这是刻意制造的同核竞争，不代表日常负载。','',
'## 运行方式和证据边界','',
'三组共用同一个测试驱动和时间轴。直连按 FIFO 执行、三消费者分别复制和计算、每次分配工作区。基础组使用共享缓冲、同帧合并、持久化工作区及前缀命中。完整组叠加独立任务提前规划、块间取消、视觉优先和最新帧、缓存预算变化、后台小块和 CPU 亲和性。每轮 900 个后台计算块为满额。','',
'相机和 IMU 按时钟补发，帧槽为 CUDA 映射锁页内存。每个模型请求由多次 CUDA kernel 代替，不产生实际推理输出。缓存用真实 CUDA 分配模拟占用，命中时按假设少执行 16 个计算块。内存预算在 32/64 MiB 间人为切换。无真实 KV 张量、训练或机械臂执行。两条 CUDA 流由同一执行器同步提交，未测并发 kernel 抢占。控制为独立进程唤醒探针，非关节控制器。','',
'check.py 独立验证 DAG 工作区区间规划、耗时反馈和下游失效、磁盘预取与租约保护、轻量函数并发热切换和错误回滚。未在计时主路径热换真实模型；主基准的 Registry 为版本标记。实验属于独立模拟运行时，尚未替换 ch45 或整机后端。','',
'复现：在 Orin 的 ~/portable/ehbench 目录下执行 bash run.sh，然后 python3 control.py >control.jsonl，python3 check.py >checks.json，python3 summarize.py。需 CUDA nvcc 和 sm_87，运行会覆盖同名测试输出。']
(base/'report.md').write_text('\n'.join(lines),encoding='utf8')

