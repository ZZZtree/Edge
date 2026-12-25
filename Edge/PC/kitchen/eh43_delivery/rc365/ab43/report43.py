from pathlib import Path
import csv,math,json,statistics as st,sys
base=Path(sys.argv[1])
def get(file):
 with (base/(file+'.csv')).open(encoding='utf-8-sig') as s:return list(csv.DictReader(s))
rows=get('summary');pairs=get('pairs')
allrows=[r for r in rows if r['group']=='all']
def n(r,key):return float(r[key])
a,b,h=allrows
def drop(r,key):return 100*(1-n(h,key)/n(r,key))
def line(k,label,dp=1):
 return '|'+label+'|'+'|'.join(f'{n(r,k):,.{dp}f}' for r in allrows)+'|'
def table(items):
 return '\n'.join(['|指标|A 普通直调|B 手工复用直调|H 最新 Harness|','|---|---:|---:|---:|']+[line(*r) for r in items])
p1=table([('wall_avg','三条指令完成均值，ms'),('wall95','完成耗时 P95，ms'),('all_ms_avg','连同感知与控制全部结束，ms'),('wait_avg','动作间累计规划等待，ms'),('gate_wait_avg','回程结束到第一步提交，ms'),('replan_avg','最后改令到新计划均值，ms'),('replan95','最后改令到新计划 P95，ms'),('ttft_avg','单次千问首 token 均值，ms'),('qwen_avg','单次千问完整规划均值，ms'),('inferences','千问启动次数，含取消',0),('throughput','每秒完成指令链数',3)])
p2=table([('frames','处理帧数，目标 2500',0),('skips','跳过帧数',0),('late','已处理但晚到的帧数',0),('ontime','按时率，%',2),('age99','视觉帧龄 P99，ms',2),('calls','YOLOX 实际推理次数',0),('copy_MiB','输入逻辑复制量，MiB'),('voice99','语音分包 P99，ms'),('ctrl99','控制 P99，ms',3),('steady99','去首秒控制 P99，ms',3),('ctrl100','控制最慢周期，ms',3),('miss','控制超 10 ms，分母 4160',0),('steady_miss','去首秒超期，分母 3160',0)])
p3=table([('cpu_cores_avg','进程 CPU 平均核数',2),('cpu_cores_peak','进程 CPU 采样峰值，核',2),('threads_peak','进程线程峰值',0),('rss_mib_peak','进程 RSS 峰值，MiB'),('free_min','系统可用内存最低值，MiB'),('gpu_pct_avg','GPU 平均利用率，%'),('gpu_pct_peak','GPU 峰值利用率，%'),('gpu_mhz_avg','GPU 平均频率，MHz'),('rails_w_avg','三路电源读数之和均值，W',2),('energy_proxy_avg','每链三路电源积分粗估，J',1)])
split=['|时间线|A 平均 ms|B 平均 ms|H 平均 ms|','|---|---:|---:|---:|']
for tag,name in [('same','无改令，4 组'),('change','有改令，6 组')]:
 split.append('|'+name+'|'+'|'.join(f"{n(r,'wall_avg'):.1f}" for r in rows if r['group']==tag)+'|')
split='\n'.join(split)
dif=get('differences')
text=f"""# EdgeHarness 与无 Harness 的同输入对照

Jetson AGX Orin 64 GB，Qwen3.5-9B Q4_K_M、YOLOX-S TensorRT、Vosk 中文识别、MuJoCo 3.3.7。MAXN，CPU schedutil。使用最新四工位实验路径。以下数据仅针对板端热态回放。

**三条指令完成时间**　H 相对普通直调 A 缩短 {drop(a,'wall_avg'):.1f}%，相对已经复用的直调 B 缩短 {drop(b,'wall_avg'):.1f}%。两项对照的更快次数分别是 {dif[0]['wins']}/10 和 {dif[1]['wins']}/10。原生调度器的两组直调完成计数、租约计数均为零。

## 1. 如何保证对照有意义

|配置|千问|视觉|语音与执行|
|---|---|---|---|
|A 普通直调|整段预填充，无前缀缓存|每个读者单独复制和推理|Vosk 直调，动作结束再规划|
|B 手工复用直调|复用相同的 60 token 系统前缀，分块|同帧推理一次，分给三名读者|Vosk 直调，动作结束再规划|
|H 最新 Harness|系统前缀、分块、有界预测与协作取消|受管共享缓冲与同帧合并|流式接口、四工位、版本和依赖检查|

A、B 均未启动原生 Runtime 工作线程，跳过 Managed 的租约、水位管理、统一请求队列与预测调度。测试驱动保留三条并行负载线程，三个模型无需互相等待。为保持算子一致，三组使用相同的本机模型加载器、预分配存储、CUDA 映射输入、CUDA Graph、采样器、约束语法和后端计算代码。无 Harness 在这里指无框架调度和运行时管理，不能据此量化移除所有底层内存池的收益。三组均未启用上一轮未通过验证的额外错峰和合成 Action Chunk。

- 首先将一号包裹放入收纳槽，再把三号叠到二号上，最后把一号叠到三号上。A、B、H 是实验配置，与指令序号无关。前两条读写对象独立，最后一条依赖两者。动作时长固定为 1200、600、350 ms，前置回程窗口 500 ms。规划调用真实千问，执行使用符号状态。100 Hz MuJoCo 夹爪回程与保持为独立并发负载。未测真机、Qt 渲染或三次真实抓取。
- 每种配置各 10 轮，同一批固定时间线，4 轮无改令，3 轮单次改令，3 轮连续改令三次。改令都发生在回程期，直调在动作允许时只计算最后的有效指令，H 可能已经计算旧目标。改令耗时从最后一次替换算到首个有效计划就绪。没有模拟真机动作中急停。
- 每轮重放完全相同的两张仿真视图，每路 30 Hz、125 帧、每帧三名读者。语音为同一段 16 kHz 录音，按 40 ms 分包，与千问指令独立。检测结果按每帧归约类别与 64 位数值核对，语音比对最终转写。对照检查图像哈希、模型摘要、指令结果和语音一致性。
- 先运行前五组直调，再运行十组 H，最后运行后五组直调。直调内部交替 AB 与 BA。使用三个独立进程批次，避免未使用的 Harness 线程污染直调资源读数。每轮先预热同一条指令，预热和加载不计入成绩。分批次仍存在温度和动态频率的影响，10 组固定时间线不能外推到所有场景。

## 2. 等待时间与端到端延迟

{p1}

{split}

动作窗口总计 2650 ms。累计等待包括回程放行后和每个动作结束后等候下一步计划的时间。单次推理只取最终实际采用的 30 个请求，从直调函数入口或调度工作线程开始算起，剔除排队和已撤销请求，端到端耗时则包含全部实际干扰。比较 H 与 B 可观察到显式复用以外，预测、取消、队列和资源管理合在一起的净影响，不能归因于单一模块。

## 3. 实时性与代价

{p2}

已处理帧的帧龄从计划发布算至三名读者收到结果，超过 33.33 ms 为晚到。按时率以全部目标帧为分母，含跳帧。控制从计划时刻算到 5 次 2 ms 物理子步完成，超过 10 ms 计为超期。所有分位数合并原始样本后插值，小样本 P95 接近最大值。

{p3}

资源按 100 ms 周期采样，统一比较每轮前 4.16 秒的并发窗口。能耗粗估采用整个试次内 VDD_GPU_SOC、VDD_CPU_CV 和 VIN_SYS_5V0 的平均读数之和乘以实际结束秒数，未减去空闲功耗。该数值不是整板功耗计读数。Orin 使用共享内存，RSS 与设备分配不可直接相加。没有记录独立显存峰值或 EMC 带宽，CPU 核数为进程实际消耗核数，GPU 利用率为设备级采样。

## 4. 复核

解压后在包根目录使用 Python 3.10 或更新版本。离线复核只依赖标准库，保持断言开启。

```bash
python -X utf8 rc365/ab43/verify.py runs/20261220-ab43
```

统计在 summary.csv，逐次数据在 per_run.csv，配对差值在 pairs.csv。differences.csv 以固定种子进行一万次配对重采样，所列区间仅作样本内描述。plain1、harness、plain2 下分别保留 manifest.json、trials.jsonl、events.jsonl 和 resources.csv。直调明细在 trials.jsonl 的 requests 数组，事件文件只记录改令。

板端复跑需要已有的 EdgeHarness 工程依赖、原模型与录音。增量代码在 rc365/ab43。下面的命令使用随包的输入快照与源码，另建结果目录。未更改原版 Qt 或运行时入口。

```bash
cd ~/EdgeHarness-NDcwgT/v2.2-pool
bash rc365/ab43/frozen.sh
d="runs/ab43-$(date +%Y%m%d-%H%M%S)"
mkdir "$d"
cp runs/20261220-ab43/frames.npy "$d/"
bash rc365/ab43/run.sh "$d"
python3 rc365/ab43/verify.py "$d"
```
"""
(base/'EdgeHarness-43.md').write_text(text,encoding='utf-8')

