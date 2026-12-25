from score import *
A=analyze('plans');B=analyze('words');S=rows('steps')
names=dict(A='空手搬到右盘',B='右盘同义改写',C='原地拿起悬停',D='已持物放左盘',E='限拇食拿起',F='限拇中拿起')
def line(a):return '|'+ '|'.join(map(str,a))+'|'
def count(p):return sum(r['result']=='通过' for r in p)
def frac(p):return str(count(p))+'/'+str(len(p))
def gripstat(a):return co.Counter(r['states'].split()[0] if r['states'] else '无' for r in a if r['kind']=='A')
def stepok(r):return (parse(r['answer'])==['下','*','上','右','下','00000'][r['stage']] if r['stage']!=1 else fingers(parse(r['answer'])))
labels=['空手在物体正上方','手指已到接触位置','已夹稳，仍在桌上','持物悬空，在源位置','持物悬空，在右盘上方','物体已放稳，未松手']
goals=['下降','拇指与至少另一指闭合','抬升','右移','下降','松开']
assert len(A)==len(B)==76 and len(S)==96
assert [(r['kind'],r['i']) for r in A]==[(r['kind'],r['i']) for r in B]
for v in S:v['ok']=stepok(v)
L=['# MotionRuntime 11 · 千问动作编排独立测试','',
'端侧 Qwen3.5-9B Q4_K_M，Orin。16 件物品，输入名称、形状和尺寸。控制器假设各次移动可准确到位。任务仅检查动作顺序和单指状态，不调用物理求解器、视觉模型或真实硬件。','',
'主要结果：两种输出协议都未得到完整合格计划。中文组 32 次空手搬到右盘全部省略抬升。明确限定二指时，首次指组匹配 11/12，但任务仍有顺序错误。单步中从悬空到接触两种状态对 16 件物品都给出了完全相同的闭合指令。单步对握按最低条件评分，不能证明物体适配。','', '## 整段规划','','|目标|五位编码|中文动作|','|---|---:|---:|']
for k,name in names.items():L.append(line([name]+[frac([r for r in a if r['kind']==k]) for a in [A,B]]))
L.append(line(['合计',frac(A),frac(B)]))
for title,a,askname in [('五位编码',A,'asks'),('中文动作',B,'wordasks')]:
 stats=rows(askname)
 L+=['',f'{title}：出现相邻相同动作 {sum(r["loop"] for r in a)}/76。去掉首次请求，中位时延 {st.median(r["ms"] for r in stats[1:]):.1f} ms。首次非全张开指令分布（A 组）{dict(gripstat(a))}。',f'首个未满足的条件和通过情况：{dict(co.Counter(r["result"] for r in a))}。']
L+=['','## 独立下一步判断','','每个物品单独给六种正确的中间状态。每个问题互相独立，没有用前一项的模型答案更新状态。','',
'|状态|验收动作|通过|模型输出分布|','|---|---|---:|---|']
for j in range(6):
 a=[r for r in S if r['stage']==j]
 assert len(a)==16
 L.append(line([labels[j],goals[j],str(sum(r['ok'] for r in a))+'/16',dict(co.Counter(r['answer'] for r in a))]))
L+=['',f'单步合计 {sum(r["ok"] for r in S)}/96，六个状态全对的物品 {sum(all(r["ok"] for r in S if r["i"]==i) for i in range(16))}/16。','',
'## 规则和范围','',
'五位从左到右为拇、食、中、环、小，1 握、0 张。两种格式均允许任意非空指组与全张开。语法只限制合法词表、格式和长度，没有指定动作先后。中文版本另外要求最短序列、避免重复、显式结束，所以比较包含提示和编码差异。二进制最多 12 步，中文最多 11 步。完整任务可在 6 步内完成。','',
'符号验收假设桌面抓取在物品处闭合拇指及至少一根其他手指即可形成对握。初始空手时允许多次分步闭指；到位前在空中提前闭合判错。桌面不可平移，已持物时须保持对握到支撑面，完成时检查物体位置与手指状态。重复设置同一指态仅标记冗余，不单独算失败。E 和 F 用同六件物品验证明确的单指限制，不能作为自主选型得分。此规则适用于本轮对握任务，未涵盖勾取等其他抓法。','',
'## 物件实例','','|物品|二进制右盘任务原文|中文右盘任务原文|','|---|---|---|']
for a,b in zip(A,B):
 if a['kind']=='A':L.append(line([a['item'],a['answer'],b['answer']]))
print('\n'.join(L[:31]))

N=rows('natural')
L+=['','## 不限词表的中文短答','','同一 GGUF，使用本机 llama-server 的官方聊天模板，关闭思考，贪心生成，8 个样本，最长 112 tokens。没有使用 EdgeHarness 语法约束。后端和提示也变化，因此只用于诊断。自由文本答案不与脚本统计合并。','']
for r in N:
 L.append(f"- {r['item']}（{r['finish']}）　{r['answer']}")
L+=['','原始输入和输出保存在 results。复跑依赖 Orin 原 EdgeHarness 和模型。备份结果后依次在本项目下运行 bash watch.sh plan、wordplan、onestep、natural。Windows 本地运行 report.py 生成汇总。']
(dest/'MotionRuntime-11.md').write_text('\n'.join(L),encoding='utf8')
with (dest/'MotionRuntime-11.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['类型','物品','任务','输入','输出','结果','耗时ms'])
 for a,k,title in [(A,'asks','五位编码'),(B,'wordasks','中文动作')]:
  logs=rows(k);assert len(a)==len(logs)
  for v,z in zip(a,logs):
   assert v['answer']==z['raw']
   w.writerow([title,v['item'],names[v['kind']],v['text'],v['answer'],v['result'],z['ms']])
 for v,z in zip(S,rows('stepasks')):
  assert v['answer']==z['raw']
  w.writerow(['单步',v['item'],labels[v['stage']],v['user'],v['answer'],'通过' if v['ok'] else '未通过',z['ms']])
 for v in N:w.writerow(['中文短答',v['item'],'搬到右盘',v['user'],v['answer'],'人工核查',''])
import zipfile
z=dest/'MotionRuntime-11.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for key in ['*.py','*.sh','results/*.*']:
  for p in Path('.').glob(key):pack.write(p)
 for suf in ['md','csv']:
  p=dest/('MotionRuntime-11.'+suf);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None
