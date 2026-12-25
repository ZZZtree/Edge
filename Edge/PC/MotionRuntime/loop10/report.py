import json,csv,zipfile,statistics
from pathlib import Path
out=Path.home()/'Downloads'
def read(k):return list(map(json.loads,Path('results/'+k+'.jsonl').read_text(encoding='utf8').splitlines()))
F,U,R=map(read,['feedback','audit','retry'])
G={r['idx']:r for r in read('general')}
assert len(F)==len(U)==len(R)==32
L=['# MotionRuntime 10 · 千问闭环重规划测试','',
'在 Orin MuJoCo 选择 09 的 16 件物品，每件取原高度下的前两种摆放，初始偏航分别为 0° 和 −30°。复用同一到位状态，与之前五指直接抓取和三候选策略对照。手型选择对千问开放。未覆盖全部 512 组。','',
'|方式|完成搬运|','|---|---:|','|五指原位直接执行|4/32|','|09 三候选|5/32|','|千问最多五轮|4/32|','|叠加剩余空间筛查与完整预演重试|5/32|','',
'在原位即能完成的棉花糖 #56 上，千问第一次选错，第二次找回。方块 #200 原位失败，第三次右移通过。糖浆瓶 #152 原位本就可行，五轮模式首次正式抬升失败，重置后改为三指右转成功。其相对抬升末态横移误差 8.41 mm，但相对原始目标偏移约 42 mm，未测试放置。扩大搜索的计算量远超过 09，本批无净成功数优势。','',
'## 决策和保护','',
'初次提示含物品、名义宽度、初始偏航及动作说明。每轮给千问文字反馈，包含已试动作、失败原因或接触状态、升高量。输出受语法约束，不能重复相同指组和腕部组合。没有直接读取 RGB。千问可要求执行，预演未达标则由运行时拦截并强制选择不同方案。','',
'首阶段共 144 次半程预演。5 次达到升高 40–60 mm 且保持对向接触，千问均选择执行，4 次搬运成功。另有 112 次在未达标时请求执行，全部被拦截。第 5 次失败预演后直接停止，27 个未放行起点均没有再询问第 5 次的执行判断。首阶段各起点都没有自主切换指组。首阶段决策含模型及预演中位 4.59 秒，排除正式执行，后台另有单线程核对作业，不作精确性能基准。','',
'## 剩余候选检查与补测','',
'三种手型分别搭配原位、X ±5、Y ±8、升高 10、降低 5 mm、偏航 ±30°。新增偏航用三轴滑台加绕抓取中心的受控铰链近似，350 ms 完成，非完整机械臂逆运动学。副本在同一初态独立重放，不累加位移。','',
'独立枚举 32 × 27 种组合。物压桌 567，手碰桌 95，未夹持 98，抬升脱离 36，半程高度未过线 31。剩下 37 个半程合格组合均核对完整结果，22 成功、11 抬升失败、4 横移失败，仅 5 个起点至少存在一个通过全流程的方案。未判为合格的组合不再横移验证。','',
'对未完成的起点，复用枚举中的半程信息，仅将未尝试且可通过半程的候选提供给千问。没有把独立核对的完整搬运结果送入选型。千问重选后在副本预演至横移完成，再根据结果让模型决定，运行时仅放行完整预演成功的动作。5 次补测千问都要求执行，运行时只放行 1 次。重试恢复初始状态，不能证明能够从物体滑落后的新状态自主恢复。模型与验证共用同一仿真参数。','',
'验收沿用 09。手碰桌或物压桌达到 4 mm 即停。检查抬升与横移末段 41 次升高保持 90–110 mm、至少 39 次对向接触。横移相对抬升后目标 X +100 mm，水平误差不超过 15 mm。','',
'## 逐场景结果','','|编号|物品|原位|09|千问逐轮方案|首阶段|补测后|','|---|---|---|---|---|---|---|']
with (out/'MotionRuntime-10.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['编号','物品','角度','阶段','轮次','方案','预演','千问要求执行','运行时拦截','正式结果'])
 for a,b,r in zip(F,U,R):
  k=a['meta'];idx=k['idx'];g=G[idx]
  assert idx==r['idx']==b['meta']['idx'] and len(b['seq'])==27
  L.append('|'+ '|'.join(map(str,[idx,k['item'],g['base']['status'],(g['live'] or {}).get('status','未执行'),' → '.join(v['plan'] for v in a['steps']),a['status'],r['status']]))+'|')
  for j,v in enumerate(a['steps'],1):
   w.writerow([idx,k['item'],k['yaw'],'首阶段',j,v['plan'],v['reason'],v['approved'] if j!=5 or v['reason']=='可执行' else '轮次上限',v['blocked'],a['status'] if v['approved'] and not v['blocked'] else ''])
  for j,v in enumerate(r['hist'],1):
   w.writerow([idx,k['item'],k['yaw'],'重置后完整预演',j,v['plan'],v['result'],v['judge']=='执行',v['judge']=='执行' and not v.get('live'),v.get('live',{}).get('status','')])
L+=['','数据包保留原始请求与逐步物理结果。复跑依赖 Orin 上既有模型、资产和 EdgeHarness 环境。先备份 results，运行 bash watch.sh feedback、bash offline.sh、bash watch.sh retry，再运行 bash watch.sh film 和 bash watch.sh film2。Windows 本地运行 video.py 和 report.py。']
(out/'MotionRuntime-10.md').write_text('\n'.join(L),encoding='utf8')
z=out/'MotionRuntime-10.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for key in ['*.py','*.sh','results/*.*']:
  for p in Path('.').glob(key):pack.write(p)
 for suf in ['mp4','md','csv','png']:
  p=out/('MotionRuntime-10.'+suf);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None
print(z.stat().st_size)
