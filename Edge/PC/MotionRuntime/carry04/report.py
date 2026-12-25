import json,statistics as st,math
from pathlib import Path
data=[json.loads(l) for l in Path('results/bench.jsonl').read_text(encoding='utf8').splitlines()]
assert len(data)==108
base=[r for r in data if not r['rep']]
assert len({(r['c'],r['grip'],r['rep']) for r in data})==108
for r in base:
 for q in data:
  if (r['c'],r['grip'])==(q['c'],q['grip']):
   assert all(q[k]==r[k] for k in ('gate','peak','lift','carry'))
lines=['# MotionRuntime 04 · 抓取验收与动作时延','',
'Orin 单进程 MuJoCo。重放 02 的 axis 轨迹与视觉末端修正，核对到位误差。复用原关节角度和驱动设置，未提高电机扭矩。每个位置和手型预热一次、计时五次，重复用于计时。未运行相机、千问与异步调度。','',
'手指与物品穿透只记录。每 5 ms 采样，手部碰桌或物品与桌面穿透达到 4 mm 均判失败，阶段结束检查。闭指后要求拇指和其他手指共同接触。抬升末段 41 个采样升高均在 90–110 mm 且至少 39 个样本对向接触。横移从抬升末态计，要求水平位移相对 [100,0] mm 的误差不超过 15 mm，途中高度至少 90 mm，结束满足保持条件。未测试放下。','',
'|动作（含等待）|仿真 ms|板端计算中位 ms|样本数|','|---|---:|---:|---:|']
for k,name in zip(['down','close','lift','carry','all'],['下降','闭指稳定','抬升保持','横移保持','完整横移路径合计']):
 rows=[r['stages'] for r in data if r['rep'] and (k if k!='all' else 'carry') in r['stages']]
 if rows:
  def val(s,key):return s[k][key] if k!='all' else sum(v[key] for v in s.values())
  lines.append(f'|{name}|{val(rows[0],"sim")}|{st.median(val(s,"wall") for s in rows):.2f}|{len(rows)}|')
lines+=['','峰值单位 mm，各列取所执行各阶段最大值，两个桌面违规可重叠。','',
'|物品|指组|手物|手桌|物桌|结果|','|---|---|---:|---:|---:|---|']
for r in base:
 a,b,c=r['peak']
 status={'pass':'抬升未通过','hand_table':'手碰桌','object_table':'物品压桌','no_opposition':'缺少对向接触'}[r['gate']]
 if r['lift']:status='横移通过' if r['carry'] else '横移未通过'
 lines.append(f"|{r['item']}|{r['grip']}|{a}|{b}|{c}|{status}|")
 if r['carry']:
  x,y,z=r['stages']['carry']['xyz']
  print(r['err'],math.hypot(x-100,y))
lines+=['','放宽手物穿透后新增准入 0 组。物品压桌 12 组，手部碰桌 1 组，缺少对向接触 3 组，2 组进入抬升。仅棉花糖五指抓取通过横移。横移相对抬升末态误差 4.96 mm，抓取过程物体已侧移，相对原始物品位置加 100 mm 的目标误差为 39.27 mm。各阶段中位数来自不同样本，完整耗时逐次加总后取中位数。','', '复跑依赖 Orin 上原 EdgeHarness 仿真环境，运行 bash watch.sh bench 后执行 python3 report.py。先备份 results/bench.jsonl。']
print('extra',sum(r['extra'] for r in base))
print('\n'.join(lines))
Path('MotionRuntime-04.md').write_text('\n'.join(lines),encoding='utf8')
