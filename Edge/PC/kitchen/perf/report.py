from pathlib import Path
import csv,json,numpy as np,re
root=Path(__file__).parent
def read(f):return list(csv.DictReader(f.open(encoding="utf8")))
data=read(root/'metrics.csv')
names=list(dict.fromkeys(x['run'] for x in data))
def val(n,k,field='mean',phase='all'):
 return float(next(x[field] for x in data if x['run']==n and x['phase']==phase and x['metric']==k))
def fmt(x):return f'{x:.3f}' if abs(x)<1 else f'{x:.2f}'
out=[]
def table(head,metrics):
 out.extend(['','|指标|'+'|'.join(head)+'|','|---|'+'---:|'*len(head)])
 for title,*args in metrics:out.append('|'+title+'|'+'|'.join(fmt(val(n,*args)) for n in head)+'|')
def section(s):out.extend(['','## '+s,''])
out+=['# Orin 厨房 Harness 性能剖析','', '固定种子 23，保留第 700 步改令。每次独立加载模型、预热，再运行拉抽屉和搬运两个 12 秒片段。每轮 600 帧、6 个语言请求、6 个语音请求、4800 个控制时刻。除特别标注外，时间为毫秒，表内为均值。']
out+=['','base1、base2 为原 G 两次测量。lean 仅去除命令行预览复制、缩减帧缓冲映射并记录 CUDA 空闲量。fixed 在 lean 上固定 32 token 前缀块。cache、cache2 在 lean 上保留已核验的预热前缀。split 在 cache 上将三个 32 token 后缀块改成 64 + 32。vector 在 split 上将逐个接触点的 Python 遍历替换为数组过滤。base_touch 使用原始推理程序和原始帧缓冲，仅替换接触检查并记录逐步计时。各组无并行跑分。','', '原 64 帧映射缩到 16 帧，仍为 8 个逻辑槽、双帧步长。映射大小从 79.10 降到 19.78 MiB。原来只有部分页被访问，不能把缩减的地址空间当作实际物理内存收益。命令行每段省去 300 次预览复制，约 388.8 MB 的图像负载。']
section('时延分解')
table(names,[('公共前缀预处理','prime_start_end'),('语言排队','language_sent_start'),('语言首动作','language_sent_first'),('抓取方向决策','decision_0'),('移动方向决策','decision_1'),('松开决策','decision_2'),('语音请求结束','voice_sent_end'),('计划采集到提交渲染','frames_due_captured'),('渲染及交接','frames_captured_ready'),('视觉排队','frames_ready_start'),('视觉服务','frames_start_end'),('视觉总时延','frames_due_end'),('视觉 P95','frames_due_end','p95'),('视觉 P99','frames_due_end','p99'),('超过 40 ms 的比例 %','over40_pct')])
section('控制周期与动作时序')
out+=['控制器按 5 ms 周期运行。下表延迟为实际启动相对计划时刻的滞后，不能当作物理动作的持续时间。每段 12 秒由脚本设定。']
table(names,[(title+' 控制间隔 P99','control_interval','p99',phase) for phase,title in [('230-G','抽屉'),('231-G','搬运')]]+[(title+' 启动滞后 P99','late','p99',phase) for phase,title in zip('approach grip lift transfer lower release withdraw check'.split(),'接近 夹持 抬升 横移 下放 松开 撤回 复核'.split())])
ticks=[n for n in names if (root/n/'231-G.ticks').exists()]
if ticks:
 section('控制计算热点')
 out+=['后缀分块和接触优化测试增加逐步计时。计时覆盖 a.tick()，包括物理推进和接触检查。横移末段取第 1361 至 1560 步。']
 table(ticks,[(label,k,'mean','231-G') for label,k in [('单步计算','tick_compute'),('横移单步计算','transfer_compute'),('横移末段单步计算','late_transfer_compute'),('末段计算超过 5 ms 比例 %','late_transfer_over5_pct')]])
section('资源采样')
table(names,[('整机 RAM 峰值 MB','RAM','max'),('GPU 平均忙碌率 %','GPU'),('GPU P99 %','GPU','p99'),('GPU 与 SoC 电源轨 mW','GPU_SOC_mW'),('CPU 与 CV 电源轨 mW','CPU_CV_mW')]+[(p+label,k+metric,agg) for p,k in [('仿真','sim'),('推理','worker')] for label,metric,agg in [(' RSS 峰值 MiB','VmRSS','max'),(' 共享内存 RSS 峰值 MiB','RssShmem','max'),(' 线程峰值','Threads','max'),(' 平均活跃线程','Active','mean'),(' CPU 平均核数','Cores','mean'),(' 最忙线程平均核数','Hot','mean'),(' 交换峰值 MiB','VmSwap','max')]])
section('一致性检查和显存口径')
out+=['metrics.py 对照 base1 的两段逐帧关节与自由物体位置，要求 600 份 qpos 完全相同。下表另核对语言选择、视觉标签与资源池借还。CUDA 空闲量来自每段结束时 cudaMemGetInfo，取两次较小值。','', '|组|动作序列|一致视觉标签数|借出与归还|CUDA 空闲 GiB|','|---|---|---:|---:|---:|']
for n in names:
 d=root/n
 a=read(d/'language.csv');b=read(d/'frames.csv');r=read(d/'runtime.csv')
 assert len(a)==6 and len(b)==600 and len(r)==2
 seq=''.join(x['choice'] for x in a)
 assert seq==''.join(x['choice'] for x in read(root/'base1/language.csv'))
 assert all(x['returned']==x['granted'] for x in r)
 labels=sum(x['label']==y['label'] for x,y in zip(b,read(root/'base1/frames.csv')))
 free=[int(v)/2**30 for v in re.findall(r'CUDA_BYTES \S+ (\d+)',(root/(n+'.log')).read_text(encoding='utf8',errors='replace'))]
 out.append(f"|{n}|{seq}|{labels}/600|{sum(int(x['returned']) for x in r)}|{fmt(min(free)) if free else '未采集'}|")
out+=['','Orin 使用统一内存。CUDA 空闲量和 RSS 不可相加。日志中 Qwen CUDA 模型缓冲 5080.88 MiB、KV 32 MiB、循环状态 100.50 MiB、计算缓冲 502.02 MiB，合计 5715.40 MiB。此数只覆盖上述四项，未计 TensorRT、EGL、驱动等开销。整机功耗与单进程功耗不能从两条电源轨直接推算。','', 'tegrastats 每 250 ms 采样，CPU 数据来自 /proc，CLK_TCK 为 100。活跃线程指相邻采样间有 CPU 时间增加的线程。每个采样窗口取最忙线程的 CPU 核数后再平均。RSS 峰值为动作期间采样最大值，可能遗漏瞬时尖峰。']
(root/'PROFILE.md').write_text('\n'.join(out)+'\n',encoding='utf8')
