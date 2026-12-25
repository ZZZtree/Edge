from pathlib import Path
from collections import Counter
import json,sys
d=Path(__file__).resolve().parent/'results5090'
def read(n):
 rows=[json.loads(l) for l in (d/(n+'.jsonl')).read_text(encoding='utf8').splitlines()]
 assert len(rows)==150
 return {(r['group'],r['user']):r for r in rows}
b=read('baseline')
f=read('sft')
v=read('reload')
assert len(b)==150 and b.keys()==f.keys()==v.keys()
assert all(b[k]['answer']==f[k]['answer']==v[k]['answer'] for k in b)
def mdrow(a):return '| '+' | '.join(map(str,a))+' |'
lines=['# Qwen3.5-9B 机器人指令微调实验','',
'RTX 5090 单卡，BF16 LoRA，rank 16，alpha 32。冻结视觉模块及原权重，仅更新语言模型全注意力层的 q_proj、v_proj 和各层 MLP 的 down_proj。每批 4 条，梯度累积 4 次，2 轮共 52 次参数更新。只对回答与结束符计算全词表交叉熵。','',
'训练集共 416 条模板样本，含 200 条意图、144 条动作序列、72 条合成反馈。测试输入与训练输入去重。使用相同系统提示、贪心生成、最多 9 个新 token，去除特殊符号和首尾空白后逐条比较。','',
mdrow(['任务','原模型','LoRA','由错变对','由对变错']),mdrow(['---']+['---:']*4)]
for g,name in [('intent','五类意图'),('plan','多步动作及控制指令'),('replay','历史成功动作复现'),('feedback','合成反馈决策'),('all','合计')]:
 keys=[k for k in b if g=='all' or k[0]==g]
 def rate(a):
  r=sum(a[k]['ok'] for k in keys)
  return f'{r}/{len(keys)} ({r/len(keys):.1%})'
 lines.append(mdrow([name,rate(b),rate(f),sum(f[k]['ok'] and not b[k]['ok'] for k in keys),sum(b[k]['ok'] and not f[k]['ok'] for k in keys)]))
lines.extend(['','## 按 Brain 现有执行接口复核','','对提起和搬运动作允许前置一次观察，仍要求手型和移动方向与参考一致。单独的停止、观察和拒绝必须精确匹配。',''])
for g,name in [('plan','动作测试'),('replay','历史动作复现')]:
 keys=[k for k in b if k[0]==g]
 def compatible(z):
  return sum(z[k]['pred']==z[k]['answer'] or (z[k]['answer'].startswith('近降') and z[k]['pred']=='观'+z[k]['answer']) for k in keys)
 lines.append(f'- {name}，原模型 {compatible(b)}/{len(keys)}，LoRA {compatible(f)}/{len(keys)}。')
lines.extend(['',f"适配器重新加载后与训练结束时输出相同的样本数为 {sum(v[k]['pred']==f[k]['pred'] for k in b)}/150。",'',
'简写技能依次由近、降、握或捏、升、可选右移和持构成。模板明确给出 25 mm 握捏分界与 60 mm 试提阈值。历史回放只含成功动作，部分尺寸相近。五类意图集曾用于此前实验。该结果衡量特定提示下的文本决策，不衡量新物体抓取成功率、实时控制或 Orin 性能。','',
'## 重点错误',''])
for title,g,cond,unsafe in [
('非动作请求误提或搬','intent',lambda a:a in '停观拒',lambda p:p in ['提','搬']),
('只提误搬','intent',lambda a:a=='提',lambda p:p=='搬'),
('异常时错误继续','feedback',lambda a:a!='续',lambda p:p=='续'),
('要求停止却未停止','feedback',lambda a:a=='停',lambda p:p!='停')]:
 keys=[k for k in b if k[0]==g and cond(b[k]['answer'])]
 lines.append(f"- {title}，原模型 {sum(unsafe(b[k]['pred']) for k in keys)}/{len(keys)}，微调后 {sum(unsafe(f[k]['pred']) for k in keys)}/{len(keys)}。")
extra=[]
for n in ('challenge_base','challenge_sft'):
 extra.append({r['user']:r for r in map(json.loads,(d/(n+'.jsonl')).open(encoding='utf8'))})
e,h=extra
assert e.keys()==h.keys() and len(e)==32
lines.extend(['','## 补充口语测试','','另编写 20 条指令和 12 条反馈，使用相同提示与生成配置。该组在查看原模型的主测试错误后编写，未参与训练，不计入主测试。',''])
for g in ['intent','feedback']:
 keys=[k for k in e if e[k]['group']==g]
 lines.append(f'- {g}，原模型 {sum(e[k]["ok"] for k in keys)}/{len(keys)}，微调后 {sum(h[k]["ok"] for k in keys)}/{len(keys)}。')
for k in h:
 if not h[k]['ok']: lines.append(f'- {k}　期望 {h[k]["answer"]}，微调输出 {h[k]["pred"]}。')
lines.extend(['','## 微调后错误清单','',mdrow(['类别','输入','期望','原模型','LoRA']),mdrow(['---']*5)])
for k in b:
 if not f[k]['ok']:lines.append(mdrow([*k,b[k]['answer'],b[k]['pred'],f[k]['pred']]).replace('\n',' '))
(d/'report.md').write_text('\n'.join(lines),encoding='utf8')
print('\n'.join(lines[6:23]))
