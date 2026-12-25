import json,csv,statistics as st,pathlib,zipfile
from pathlib import Path
def read(s):
 with open(s+'.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
rows=[json.loads(s[7:]) for s in Path('profile_open.log').read_text(encoding='utf8').splitlines() if s.startswith('RESULT ')]
assert ''.join(r['mode'] for r in rows)=='ABBA'
assert all(r['ok'] and r['contacts']==rows[0]['contacts'] and r['off']==rows[0]['off'] and [t[0] for t in r['plans']]==['AD','D3','A1'] for r in rows)
for k in ['physics','touch','draw']:assert len({x[k][0] for x in rows})==1
def avg(g,k):
 return st.mean((r[k][1] if isinstance(r[k],list) else r[k]) for r in rows if r['mode']==g)
out=['# EdgeHarness 在 Orin 上的分拣与堆叠性能核查','',
'## 当前开放目标工位实测','',
'同一进程预热后按 A、B、B、A 执行。A 直接串行调用现有动作与模型。B 把后续三条草案交给后台线程串行推理，并将接触体名称查找改成按几何体编号查表。两边均使用同一个本地 llama.cpp 服务、文件锁、场景、执行器和稳定判据。这里比较两个新增策略，未加载完整 C++ Runtime，也没有禁用 MuJoCo 自带计算。','',
'布局种子 8。当前指令为“把三角形块堆叠到圆形块上面”。队列依次为“把正方形放在长方形上面”“把长方形放到对应槽位”“把正方形放进正方形槽”。只评估排队请求生成草案的开销，三条未执行，均读取初始形状清单。真实调度需在派发前复核依赖与状态。','',
'| 指标 | A 串行 | B 预规划与查表 | B 相对变化 |','|---|---:|---:|---:|']
for k,label in [('plan','首条规划 s'),('move','动作与验收 s'),('physics','其中物理控制步 s'),('touch','其中接触查询 s'),('draw','其中渲染 s'),('tail','动作结束后等草案 s'),('total','首条动作与三份草案全部就绪 s'),('cpu','仿真进程 CPU 秒'),('rss','进程峰值 RSS MiB'),('threads','进程峰值线程数'),('gpu','设备平均 GPU 负载 %')]:
 a,b=avg('A',k),avg('B',k)
 out.append(f'|{label}|{a:.4f}|{b:.4f}|{(b/a-1)*100:+.1f}%|')
out+=['','| 顺序 | 模式 | 动作 s | 物理步 P95 ms | 后续等待 s | 总计 s |','|---|---|---:|---:|---:|---:|']
for r in rows:
 out.append('|{}|{}|{:.3f}|{:.3f}|{:.3f}|{:.3f}|'.format(r['idx']+1,r['mode'],r['move'],r['physics'][2],r['tail'],r['total']))
out+=['','每轮 2972 次控制调用，每次包含 5 个 1 ms MuJoCo 子步，378 次接触查询，68 帧 960×540 离屏渲染。物理控制步包含控制计算和 mj_step。计时不含进程加载和 Qt 屏幕显示。四轮落点及接触计数一致，均通过复核。进程指标每 100 ms 采样，不含独立模型服务，GPU 为整机读数。Orin 使用统一内存，RSS 不能当成显存。仅两轮每组，顺序与系统负载仍会影响结果。','',
'## 历史模块消融，与本次实测独立','',
'以下为同一设备原有消融记录。分块实验固定 512 个输入 token、64 个输出 token、关闭前缀复用、每 33 ms 一帧。每种配置 4 轮共 600 帧。分块边界允许视觉任务先行。当前开放目标 Qt 进程未调用这一实现。','',
'| 复制压力 | 分块 token | 视觉 P99 ms | 超期帧 | 首 token ms | 生成完成 ms |','|---|---:|---:|---:|---:|---:|']
pf=read('prefill');vis=read('visual')
for r in read('overview'):
 if r['suite']!='lm':continue
 ids={x['trial'] for x in pf if x['block']==r['block'] and x['pressure']==r['pressure']}
 times=[float(x['latency_ms']) for x in vis if x['trial'] in ids]
 assert len(times)==600 and sum(t>33 for t in times)==int(r['late'])
 out.append('|{pressure}|{block}|{p99}|{late}|{ttft}|{done}|'.format(**r))
out+=['','-1 为自适应，此负载实际全选 64。首 token 延迟增加，视觉尾延迟降低。分块会改变部分生成内容。','',
'| 历史模块 | 比较 | 收益与代价 |','|---|---|---|',
'| CPU 预留 | pool4 → reserve4 | 前台 P99 23.588 → 6.332 ms，超期 159/640 → 0。后台 P99 97.803 → 117.643 ms |',
'| GPU 让行 | sync4 → yield4 | 前台 P99 68.095 → 8.997 ms。后台 P99 77.762 → 89.287 ms。针对分段复制 |',
'| GPU 并发许可 | wide → slots | 前台 P99 103.612 → 32.654 ms，临时区峰值 256 → 64 MiB |',
'| 缓冲复用 | 576 次操作 | 设备内存操作 114.871 → 28.968 ms，普通堆内存 202.977 → 209.820 ms。均未计建池 |',
'| 旧搬运仿真 | transfer X → F | 同等生成预算下视觉 P99 42.189 → 38.094 ms，首 token 324.687 → 325.614 ms。各 6 局，超 40 ms 帧 21 → 16，共各 1800 帧 |',
'| 动作即停 | transfer F → G | 请求结束 1859.124 → 330.668 ms。减少了后续生成量，不能算等工作量加速 |','',
'v2.4 历史排队对照见 compare.csv。live2 禁止提前准备，live3 允许提前 3 项。各一局，耗时 48.627 和 48.622 秒，最大控制间隔 20.13 和 9.59 ms，切换时间 145.0 和 149.5 ms。未显示整局加速。','',
'## 复核','',
'在原工程 v2.2-pool 中执行 bash v23/env.sh rc365/profile_open.py。需要原模型服务和仿真资源。profile_open.log 每行 RESULT 保存原始秒数，physics、touch、draw 数组依次为调用数、累计秒、单次 P95 毫秒。运行本目录下的 report.py 可以重新生成报告。历史数据由 overview.csv、visual.csv、prefill.csv 和 summary.csv 提供。包内不含模型、场景资源或服务密钥。']
Path('EdgeHarness-AB.md').write_text('\n'.join(out),encoding='utf8')
print('\n'.join(out[8:26]))
dst=Path.home()/'Downloads'
(dst/'EdgeHarness-AB.md').write_bytes(Path('EdgeHarness-AB.md').read_bytes())
with zipfile.ZipFile(dst/'EdgeHarness-AB.zip','w',8) as z:
 for f in Path('.').iterdir():
  if f.is_file():z.write(f)

