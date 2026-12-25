from pathlib import Path
import json,statistics as st,collections,math
d=Path(__file__).resolve().parent
b=d/'orin_v1'
def read(p):return list(map(json.loads,p.open(encoding='utf8')))
def fmt(n,l=36):return f'{n}/{l} ({100*n/l:.1f}%)'
def pct(a):return f'{st.median(a):.1f} / {sorted(a)[math.ceil(len(a)*.95)-1]:.1f}'
def table(h):return ['','| '+' | '.join(h)+' |','|'+'---|'*len(h)]
def row(*v):return '| '+' | '.join(map(str,v))+' |'
a=[r for i in range(91,97) for r in read(b/f'physical_{i}.jsonl')]
assert len(a)==len(set(x['seed'] for x in a))==36
t=[x for x in read(d/'test.jsonl') if x['group']=='intent']
lines=['# Brain 9B SFT v1 · Orin 部署与仿真验收','',
'在原项目副本 rc365/brain9_v1 中编译可选 LoRA 接口，保留 ch45。基座为板载 Qwen3.5-9B Q4_K_M，GGUF LoRA 采用 FP16，96 个张量共占 CUDA 缓冲区 20.25 MiB。通过原 edgeharness.backend.ask 和 Scheduler 提交请求。所有数据来自仿真，未连接真实机械臂。','',
'## Orin 模型输出与时延','',
'每个模型单独启动，排除一条预热，ms 和 TTFT 为原调度器记录。按顺序各跑一遍，包含前缀缓存和请求排队，未做功耗或热状态控制。意图集检查五类标签，动作集检查 Brain 能否解析成合法搬运序列，允许前置观察。混合方案用同一批搬运指令，只判断是否要求搬运。']
lines+=table(['模型','输入','有效或正确','首 token 中位/P95 ms','请求中位/P95 ms'])
for m in ['base','sft']:
 for group,slice_,file in [('原始尺寸',slice(0,36),'native'),('宽度及规则',slice(36,72),'native'),('五类意图',slice(72,138),'native'),('混合意图',slice(0,36),'hybrid')]:
  rs=read(b/f'{file}_{m}.jsonl')[1:][slice_]
  assert len(rs)==(66 if group=='五类意图' else 36)
  assert all(r['status']=='ready' for r in rs)
  if group=='五类意图':
   assert all(r['user']==q['user'] for r,q in zip(rs,t))
   ok=sum(r['raw']==q['answer'] for r,q in zip(rs,t))
  elif file=='hybrid':
   requests=read(d/'hybrid_input.jsonl')
   assert all(q['user']==r['user'] for q,r in zip(requests,rs))
   ok=sum(r['raw']=='搬' for r in rs)
   lookup={q['id']:r for q,r in zip(requests,rs)}
   for x in a:
    for p in ['fixed','rsi']:
     x['runs'][m+'_hybrid_'+p]=x['runs']['geometry_'+p] if lookup[x['seed']]['raw']=='搬' else dict(reason='invalid_intent',ok=False,committed=False,trace=[])
  else:ok=sum(r['raw'].removeprefix('观') in ['近降握升右持','近降捏升右持'] for r in rs)
  lines.append(row(m,group,fmt(ok,len(rs)),pct([r['ttft'] for r in rs]),pct([r['ms'] for r in rs])))
lines+=['','## MuJoCo 物理结果','',
'从原工程 6 种尺寸圆柱体各取 6 个横放场景，摆角为 ±30°、±52°、±70°。每条指令均要求上提 100 mm、右移 100 mm 并保持。固定参数组尝试默认值和两个固定偏移。RSI 组尝试默认值和按其他五种尺寸的 30 条场景经验排序的两个偏移。每组最多三次预演。预演通过才正式执行，实际执行还须通过原始视觉验收和物理审计，包括末段稳定接触、高度、水平误差及禁止碰撞检查。','',
'分阶段运行。先用板上三视角生成观测，再将模型输出送入仿真，重置时逐条确认观测一致。相同种子、手势、参数的结果只计算一次，跨组复用。混合方案在意图通过后按原 configure 的规则调用几何分支，几何单独组默认已知搬运目标。未测在线连续闭环总时延。']
lines+=table(['模型与策略','开始预演','正式执行','成功','±30°','±52°','±70°'])
for k in sorted(a[0]['runs']):
 rs=[x['runs'][k] for x in a]
 lines.append(row(k,sum(bool(r['trace']) for r in rs),sum(r['committed'] for r in rs),fmt(sum(r['ok'] for r in rs)),*[fmt(sum(x['runs'][k]['ok'] for x in a if abs(x['angle'])==ang),12) for ang in (30,52,70)]))
lines+=['','base 为原模型，sft 为本次适配器。original 为原尺寸提示，aligned 显式给出估计宽度、长度、角度及 25 mm 阈值。hybrid 表示意图加原几何规则，按未取整的观测宽度小于 28 mm 使用捏。fixed 与 rsi 的差异仅在备用偏移。','',
'## 配对变化及失败原因']
for m in ['base','sft','geometry']:
 for g in (['original','aligned','hybrid'] if m!='geometry' else ['']):
  k=m+'_'+(g+'_' if g else '')
  z=[(x['runs'][k+'fixed'],x['runs'][k+'rsi']) for x in a]
  lines.append(f"\n- {k}rsi 相对 fixed 新增成功 {sum(not i['ok'] and j['ok'] for i,j in z)}，丢失成功 {sum(i['ok'] and not j['ok'] for i,j in z)}。RSI 最后一次预演或执行结果为 {dict(collections.Counter(j['reason'] for i,j in z))}。")
lines+=['','## 5090 BF16 推理与 PC 仿真对照','',
'此组使用 Transformers 贪心解码，无板端语法约束。三视角输入、精度和仿真环境存在差别，不能据此单独归因于量化。']
lines+=table(['输入','模型','策略','合法计划','搬运成功','推理中位 ms'])
rows=[r for f in d.glob('run_*.jsonl') for r in read(f)]
assert len(rows)==432
for key in sorted(set((x['mode'],x['model'],x['policy']) for x in rows)):
 rs=[x for x in rows if (x['mode'],x['model'],x['policy'])==key]
 assert len({x['seed'] for x in rs})==36
 lines.append(row(*key,sum('hand'in x for x in rs),fmt(sum(x['ok'] for x in rs)),round(st.median(x['infer_ms'] for x in rs),1)))
lines+=['','## 每个尺寸的表现']
lines+=table(['名义直径 × 长度 mm','原模型原提示 + RSI','SFT 原提示 + RSI','SFT 规则 + RSI','SFT 混合 + RSI','几何 + RSI'])
for i,size in enumerate(['20 × 89','25 × 108','31 × 101','38 × 110','47 × 115','56 × 125'],91):
 lines.append(row(size,*[fmt(sum(x['runs'][k]['ok'] for x in a if x['i']==i),6) for k in ('base_original_rsi','sft_original_rsi','sft_aligned_rsi','sft_hybrid_rsi','geometry_rsi')]))
lines+=['','## 范围','',
'本轮仅验证单目标抓起、上提、右移和保持。经验库固定，未持续训练。模型从结构化观测生成计划，阶段反馈及中止由 MotionRuntime 处理。结果无法外推到任意物体、实机或持续视觉问答。试验采用复用的历史场景与少量固定指令，不能当作完全未见的泛化测试。']
(b/'report.md').write_text('\n'.join(lines),encoding='utf8')
print('\n'.join(x for x in lines if x.startswith('|')))
