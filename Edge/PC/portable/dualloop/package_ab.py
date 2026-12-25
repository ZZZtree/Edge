import csv,zipfile,json
from pathlib import Path
p=Path(__file__).parent
def load(n):return list(csv.DictReader((p/n).open(encoding='utf-8-sig')))
t=load('timing.csv')
r=load('orin_results.csv')
assert len(t)==4 and len(r)==24
a=sum(float(x['async']) for x in t)
s=sum(float(x['serial']) for x in t)
lines=['| 批次 | 串行 (s) | 异步 (s) | 总耗时缩短 |','|---|---:|---:|---:|']
for x in t:lines.append(f"| {x['batch']} | {x['serial']} | {x['async']} | {x['reduction_pct']}% |")
lines.append(f'| 合计 | {s:.3f} | {a:.3f} | {100*(1-a/s):.2f}% |')
for mode,name in [('serial','串行'),('async','异步')]:
    g=[x for x in r if x['mode']==mode]
    ok=[x['seed'] for x in g if x['status']=='done']
    lines.append(f"\n{name}组后续规划累计等待 {sum(float(x[mode+'_wait_ms']) for x in t):.2f} ms。首答通过检查 {sum(int(x['first_valid']) for x in g)}/12，纠正后通过 {sum(int(x['valid']) for x in g)}/12。执行成功 {len(ok)}/12（编号 {','.join(ok)}）。抓取失败后请求模型复核 {sum(bool(x['reconsider']) for x in g)} 次，实际换手势 {sum(int(x['replaced']) for x in g)} 次。")
lines.append('\n本轮节省的是得到任务结果的时间，包含失败返回。没有观察到提前规划带来成功率改善。蓝色方盒抬升首答为观察，经带末步提示的纠正后得到合规计划，物理执行仍失败。建议保留提前规划，优先排查抬升确认、目标复查和物理审计。')
src=(p/'ablation.md').read_text('utf8')
(p/'TestReport.md').write_text(src.replace('{{ORIN}}','\n'.join(lines)),'utf8')
files=[*p.glob('ab12*'),*p.glob('rig45/*.py')]
files +=[p/x for x in 'TestReport.md summarize_ab.py probe24.py equal24.py validate24.py vertical48.py probe24.jsonl equal24.jsonl validate24.jsonl vertical48.jsonl pc_results.csv orin_results.csv timing.csv'.split()]
with zipfile.ZipFile(p/'AB-tests.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in files:z.write(f,f.relative_to(p))
with zipfile.ZipFile(p/'AB-tests.zip') as z:assert z.testzip() is None
print('\n'.join(lines))
