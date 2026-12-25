from pathlib import Path
import statistics,json,zipfile
out=Path.home()/'Downloads'
def rows(k):return [json.loads(l) for l in Path('results/'+k+'.jsonl').read_text(encoding='utf8').splitlines()]
base=[r for r in rows('servo') if not r['live']]
groups=[[r for r in rows(k) if r['live']] for k in ['servo','warn','binary','fast']]
assert all(len(g)==8 for g in groups)
t=['# MotionRuntime 06 · 闭指过程中判断和修正','',
'Orin MuJoCo，固定 05 轨迹。六件物品原高度五指，加饮料罐降低 15 mm 五指和棉花糖提高 10 mm 三指。后两组有意加入失败和成功对照，不代表总体成功率。每个配置一次。','',
'每 5 ms 检查手碰桌或物品压桌达到 4 mm，立即终止。闭指 150、200、250、300、400、500 ms 及首次压桌达到 2.4 mm 时查询。相机分割框位移与接触信息转为文字。模型推理时仿真暂停。以闭指起点为计时零点，表中预警是观测点首次单侧手指接触且压桌达到 2.4 mm。','',
'直接组从七个动作选一。告警组额外标记单侧下压。分步组先由规则给出危险或正常，模型决定中断或继续，中断时再选方向。只执行上移或水平修正，其他未支持方向转暂停。每次 5 mm 用时 120 ms，保持手指目标后续接原轨迹，至多三次。规则组在同样的查询点第一次单侧告警时直接上移一次。','',
'|配置|固定轨迹|首次预警 ms|固定组超限 ms|直接|告警|分步及动作|规则上移|','|---|---|---:|---:|---|---|---|---|']
for b,g,w,v,f in zip(base,*groups):
 assert all(a['idx']==b['idx'] for a in (g,w,v,f))
 t.append(f"|{b['item']}{b['grip']}{b['dz']:+} mm|{b['status']}|{f['changes'][0] if f['changes'] else '—'}|{b['ms']-400 if b['status']=='物压桌' else '—'}|{g['status']}|{w['status']}|{v['status']} {' '.join(v['changes'])}|{f['status']}|")
t+=['','## 推理端耗时','']
from collections import Counter
for k in ['asks','warnasks','binaryasks']:
 a=rows(k)
 t.append(f"- {k} 共 {len(a)} 次，输出 {dict(Counter(r['raw'] for r in a))}，去掉首次请求的单次中位时间 {statistics.median(r['ms'] for r in a[1:]):.2f} ms。")
t+=['','时延不含渲染和控制。分步组的两次请求要分别计时。时延记录为板端实测，不能直接代表真实执行器。通过沿用 05 的抬升保持和相对横移检查，未验证放置。原始结果和输入输出在 results/*.jsonl，配套 Orin 原 EdgeHarness 项目运行。']
print('\n'.join(t[9:]))
p=out/'MotionRuntime-06.md';p.write_text('\n'.join(t),encoding='utf8')
zpath=out/'MotionRuntime-06.zip'
with zipfile.ZipFile(zpath,'w',8) as z:
 z.write(p,p.name)
 for glob in ['*.py','*.sh','results/*.*']:
  for item in Path('.').glob(glob):z.write(item)
assert zipfile.ZipFile(zpath).testzip() is None
