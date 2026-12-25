from pathlib import Path
import json,statistics as st,zipfile,csv
import numpy as np
def read(name):
 return [json.loads(x) for x in Path(name+'.jsonl').read_text(encoding='utf8').splitlines()]
old=read('live_results');new=read('native_results');micro=read('chunk_live')
def group(data,m):return [r for r in data if r['mode']==m]
def mean(data,k):return st.mean(r[k] for r in data)
def flat(data,k):return [v for r in data for v in r[k]]
def pct(data,k):return np.percentile(flat(data,k),99)
def summarize(data):
 ms=flat(data,'metrics')
 return dict(wall=mean(data,'total'),move=mean(data,'move'),ctrl=pct(data,'controls'),over=sum(t>10 for t in flat(data,'controls')),vision=pct(data,'lags'),late=sum(t>40 for t in flat(data,'lags')),service=pct(data,'frames'),ttft=mean(ms,'ttft'),first=mean(data,'plan'),cpu=mean(data,'cpu'),gpu=mean(data,'gpu'),rss=mean(data,'rss'),threads=mean(data,'threads'),render=mean(data,'render'),q=mean(ms,'ms'))
def validate(rows):
 assert [r['mode'] for r in rows]==[0,2,2,0]
 for r in rows:
  assert r['ok'] and r['contacts']==old[0]['contacts'] and np.allclose(r['off'],old[0]['off'],atol=.00001)
  assert len(r['controls'])==2972 and len(r['lags'])==125 and r['images']==68
  assert [m['raw'] for m in r['metrics']]==[m['raw'] for m in old[0]['metrics']]
  assert r['stats']['live']==0 and r['stats']['granted']==r['stats']['returned']==r['stats']['completed']==(3101 if r['mode'] else 0)
  for m in r['metrics']:assert m['tokens']==m['processed']+m['saved']
validate(old);validate(new)
assert [r['mode'] for r in micro]==[3,1,2,2,1,3]
for r in micro:
 assert len(r['lags'])==100 and r['stats']['granted']==r['stats']['returned']==104 and r['stats']['live']==0
a,b=summarize(group(new,0)),summarize(group(new,2))
print(a,b)
lines=['# EdgeHarness 原生 Runtime 接入与对照','',
'## 在开放目标工位运行同一任务','',
'Jetson AGX Orin，Qwen3.5-9B Q4_K_M，TensorRT YOLOX，MuJoCo 3.3.7。当前任务为把三角形块堆叠到圆形块上面，布局种子 8。执行期间另为三条指令生成草案，分别将正方形叠到长方形、长方形放入同形槽、正方形放入同形槽。只执行第一件，草案未执行。两边使用相同并发策略。','',
'直连组绕过 Runtime 提交，调用同一个进程内模型与 CUDA Graph，整段预填充，不复用 KV。Runtime 组通过原工程 Pipeline、EDF、资源许可和预留、前台让行、32/64 token 分块、同一会话精确前缀 KV、接触查表执行。两组共用预加载实例，直连时线程池处于空闲状态。内存差值不代表卸载框架可释放的容量。','',
'## 最终对照','',
'| 指标 | 直连 | Runtime | 相对变化 |','|---|---:|---:|---:|']
lines.insert(2,'本轮 Runtime 把视觉 P99 从 56.18 ms 降到 28.26 ms，但整局增加 0.97 秒。首条规划多用 0.31 秒，动作和验收多用 0.66 秒。控制调用超 10 ms 比例从 12.7% 升至 29.8%。对低延迟机械控制优先的场景，建议保留直连路径。')
lines.insert(3,'')
for key,label in zip(a,['整局秒','动作与验收秒','控制调用 P99 ms','控制超过 10 ms 次数 / 5944','视觉到期至完成 P99 ms','视觉超过 40 ms 帧 / 250','视觉调用 P99 ms','4 次请求平均首 token ms','首条完整规划 ms','进程 CPU 秒','设备平均 GPU %','进程峰值 RSS MiB','进程峰值线程数','渲染秒','平均完整规划 ms']):
 delta=f'{(b[key]/a[key]-1)*100:+.1f}%' if a[key] else '—'
 lines.append(f'|{label}|{a[key]:.3f}|{b[key]:.3f}|{delta}|')
lines+=['','每组两轮，顺序为直连、Runtime、Runtime、直连。均值按轮统计，P99 合并同组样本。每轮 2972 次控制、68 帧渲染、4 次千问请求、125 次检测。启动后前 5 秒按墙钟 25 Hz 读取最新 RGB，允许重复读取同一渲染帧。未采集 125 张独立画面。控制周期指标为调用耗时，未包含相邻调用间的渲染停顿。排除冷启动、Qt 绘制和模型加载。GPU 是整机采样，RSS 不等于显存。','',
'| 轮次 | 模式 | 总秒 | 视觉 P99 ms | 许可发放和归还 | 峰值 CPU/GPU 许可 | 争用计数 | 让行次数 | 复用 token |','|---|---|---:|---:|---:|---|---:|---:|---:|']
for r in new:
 s=r['stats'];ms=r['metrics']
 lines.append(f"|{r['idx']+1}|{r['mode']}|{r['total']:.3f}|{pct([r],'lags'):.2f}|{s['granted']:.0f}|{s['cpu_peak']:.0f}/{s['gpu_peak']:.0f}|{s['contention']:.0f}|{sum(m['pf_yields']+m['decode_yields'] for m in ms):.0f}|{sum(m['saved'] for m in ms):.0f}|")
lines+=['','模式 0 为直连，2 为完整工位 Runtime。每轮结果、动作接触计数及落点均通过一致性检查。许可反映并发调用，不能换算成物理 CPU 核或 GPU SM 占用。','',
'## 分块对照','',
'固定同一张初始工位画面，25 Hz，每轮 100 次检测和相同四条指令，三种模式正反序各一轮。均走原生 Runtime，无动作。模式 3 和 1 单独改变分块，模式 2 还开启 KV 与自适应。','',
'| 模式 | 视觉 P99 ms | 超期 / 200 | 平均首 token ms | 平均完成 ms | 分块总数 | 复用 token | 让行次数 |','|---|---:|---:|---:|---:|---:|---:|---:|']
for m,title in [(3,'整段'),(1,'固定 64'),(2,'自适应 + KV')]:
 rows=group(micro,m);ms=flat(rows,'metrics')
 assert all(r['plans']==['CB','AD','D3','A1'] for r in rows)
 line=f"|{title}|{pct(rows,'lags'):.2f}|{sum(t>40 for t in flat(rows,'lags'))}|{mean(ms,'ttft'):.2f}|{mean(ms,'ms'):.2f}|{sum(x['blocks'] for x in ms):.0f}|{sum(x['saved'] for x in ms):.0f}|{sum(x['pf_yields']+x['decode_yields'] for x in ms):.0f}|"
 lines.append(line);print(line)
lines+=['','## 接入过程与限制','',
f"首版按每个控制步跨线程回调 Python，动作均值从直连的 {mean(group(old,0),'move'):.2f} 秒变为 {mean(group(old,2),'move'):.2f} 秒。最终版把五次 mj_step 放到 C++ 内，并在三个工作线程中给控制任务固定一个执行线程。这两项共同变更，没有单独归因。原版回退数据保存在 live_results.jsonl。",
'',
'Qt 入口为 Orin 桌面 EdgeHarness · Marvin Runtime 对照实验。切换模式会重置工位。默认选自适应分块加 KV。客户端使用本地模型实例，独立于原 HTTP 服务。Qt 在规划和动作期间持续检测，跑分只在前五秒施加固定检测负载。原始日志 deadline_misses 只计 Runtime 已提交任务的软截止时间，控制调用统计还包含 Python 准备和返回，两者不可混用。','',
'此版本接入原工程 C++ load/pipeline.hpp 和 runtime.hpp。adapt.py 生成仅供此工位使用的头文件，支持变长输入和动作语法采样，不改动共享原文件。Qt 和跑分共用 live.py、libeh_live.so。YOLOX 是并发负载，千问使用结构化状态，检测结果未用作形状识别。语音通道仅初始化。独立 v24 记忆、跨会话规划、图像投影器和其他非当前任务通道未参与。本机 edge_prefill_only 可选扩展未加载。旧 HTTP 推理不在计时链路，比较不含 HTTP 和跨进程开销。模型输入上限 512 token，语法输出上限 120 token。','',
'## 复现','',
'在原 Orin 工程 v2.2-pool 目录执行下列命令。完整复跑需要已部署的 load、deps、v23、Vosk、模型与工位资源。将源码放在 rc365 中，保留既有结果的副本，native_bench.py 按行追加。运行测试时不要同时启动额外的仿真负载。','',
'    bash rc365/build_live.sh','    bash v23/env.sh rc365/native_bench.py','    bash v23/env.sh rc365/chunk_live.py','    bash v23/env.sh rc365/live_ui.py','',
'原始数据含两种完整动作对照和定帧分块回放。报告生成需要 NumPy。新源码用于最终版本，早期 Python 回调数据只作回退诊断。']
d=Path.home()/'Downloads'
content='\n'.join(lines)
for folder in (Path('.'),d):(folder/'EdgeHarness-Runtime.md').write_text(content,encoding='utf8')
with zipfile.ZipFile(d/'EdgeHarness-Runtime.zip','w',8) as z:
 for f in Path('.').iterdir():
  if f.is_file():z.write(f)

