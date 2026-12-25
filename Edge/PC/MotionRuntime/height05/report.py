import csv,json,math,zipfile
from pathlib import Path
out=Path.home()/'Downloads'
a=list(map(json.loads,Path('results/scan.jsonl').read_text(encoding='utf8').splitlines()))
assert len(a)==len({(r['c'],r['grip'],r['dz']) for r in a})==144
lines=['# MotionRuntime 05 · 手腕高度扫描','','Orin MuJoCo 单手仿真，每个物品沿用 04 的一个定位末态，三种闭指模板，八个高度。只改变下降目标 Z，下降仍用 400 ms，因此下降速度也随行程改变。没有运行模型。18 组原高度的三类峰值、准入结果、抬升与横移判定全部复现。','',
'每 5 ms 采样，手碰桌或物品压桌达到 4 mm 都拦截，二者可重叠。手指与物品穿透仅记录。闭指末需要拇指和其他指接触。抬升末段 41 次升高均在 90–110 mm，至少 39 次保持对向接触。横移从抬升后计，目标 X 增加 100 mm，水平误差不超过 15 mm，全程升高至少 90 mm，结束保持。未放置。','',
'|相对高度 mm|手碰桌|物品压桌超限|进入抬升|搬运通过|饮料罐五指压桌峰值 mm|罐体水平偏移 mm|','|---:|---:|---:|---:|---:|---:|---:|']
for d in [10,5,0,-5,-10,-15,-20,-25]:
 b=[r for r in a if r['dz']==d]
 q=next(r for r in b if r['c']==4 and r['grip']=='五指')
 lines.append(f"|{d:+}|{sum(r['gate']=='hand_table' for r in b)}|{sum(r['stages'].get('close',r['stages']['down'])['peak'][2]>=4 for r in b)}|{sum(r['gate']=='pass' for r in b)}|{sum(r['carry'] for r in b)}|{q['peak'][2]:.2f}|{math.hypot(*q['stages']['close']['xyz'][:2]):.2f}|")
lines+=['','下移 90 组均未获准抬升，其中 65 组手碰桌。饮料罐五指下降结束时水平偏移均约 0.16 mm，偏移主要发生在闭指及稳定期间。下移 15 mm 时，闭指全程未采到拇指与其他手指同时接触物体中心 X 两侧。此指标仅近似反映包围情况。','',
'两次通过均为棉花糖。五指原高度、三指上移 10 mm 相对抬升后起点的横移误差分别为 4.96 和 2.05 mm。计入此前滑移后相对初始位置加 100 mm 的误差分别为 39.27 和 27.3 mm。','',
'压缩包内 scan.jsonl 保留每组各阶段结果。复跑依赖原 Orin EdgeHarness 环境和模型资产，备份 results 后依次执行 bash watch.sh scan 与 bash watch.sh visual。']
(out/'MotionRuntime-05.md').write_text('\n'.join(lines),encoding='utf8')
with open(out/'MotionRuntime-05.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('物品 指组 高度调整mm 手物峰值mm 手桌峰值mm 物桌峰值mm 闭指两侧接触采样数 闭指末水平偏移mm 抬升准入 抬升通过 横移通过'.split())
 for r in a:
  s=r['stages'].get('close')
  w.writerow([r['item'],r['grip'],r['dz'],*r['peak'],s['cross_samples'] if s else '',round(math.hypot(*s['xyz'][:2]),2) if s else '',r['gate'],r['lift'],r['carry']])
p=out/'MotionRuntime-05.zip'
with zipfile.ZipFile(p,'w',8) as z:
 for g in ['*.py','*.sh','results/*.*']:
  for v in Path('.').glob(g):z.write(v)
 for v in out.glob('MotionRuntime-05*'):
  if v.suffix in ['.csv','.md','.html']:z.write(v,v.name)
assert zipfile.ZipFile(p).testzip() is None
print('\n'.join(lines[7:15]))

