from pathlib import Path
import csv,json,zipfile,statistics as st
out=Path.home()/'Downloads'
def rows(k):return list(map(json.loads,Path('results/'+k+'.jsonl').read_text(encoding='utf8').splitlines()))
def key(r):return (r['c'],r['grip'],r['dz'])
p=rows('pred');g={key(r):r for r in rows('truth')};a=rows('asks')
assert len(g)==len(p)==len(set(map(key,p)))==36 and len(a)==72
for r in p:
 t=g[key(r)]
 r['ok']=t['carry']
 r['rule']='调整' if r['desk'] or r['peak']>=4 else '执行'
 r['either']='调整' if '调整' in (r['rule'],r['preview_pred']) else '执行'
 r['result']='搬运通过' if t['carry'] else ('抬升失败' if t['gate']=='pass' else {'hand_table':'手碰桌','object_table':'压桌','no_opposition':'缺少对向接触'}[t['gate']])
print('true',sum(r['ok'] for r in p))
L=['# MotionRuntime 07 · 闭指前预测','',
'在 Orin MuJoCo 上重放 6 件物品、3 种手型、原高度与上移 10 mm，共 36 个已测配置，每配置一次。两次成功均为棉花糖。这里只验证对已有案例的预判，不是独立泛化集。','',
'主轨迹降腕 400 ms 后停在张开状态。静态输入由双侧相机分割中心、已知尺寸、计划手型和仿真关节几何得到的指端相对位置组成。第二组复制同一状态，沿原 500 ms 闭指轨迹预演前 350 ms，另提供接触、偏移和压桌信息。副本与验证共享物理模型，已出现的碰撞可直接判定，无法等同实机预测。千问仅看文字。预测全部写盘后独立重放 36 组，包括建议调整的动作。未实际改位。','',
'|策略|正确拦截失败|误放失败|放行成功|误拦成功|','|---|---:|---:|---:|---:|']
for field,title in [('static_pred','静态千问'),('preview_pred','预演加千问'),('rule','预演碰桌或压桌≥4 mm直接拦截'),('either','任一预演判断要求调整就拦截')]:
 vals=[sum(r[field]==v and r['ok']==b for r in p) for v,b in [('调整',False),('执行',False),('执行',True),('调整',True)]]
 L.append('|'+title+'|'+'|'.join(map(str,vals))+'|')
L+=['','## 分段耗时中位数','',f"- 三视角观测含保存 {st.median(r['vision_ms'] for r in p):.1f} ms，两侧视角参与位置估计，每个物品高度组合只采集一次。",f"- 副本推进 {st.median(r['ms'] for r in p):.1f} ms。"]
for l,title in [(1,'静态'),(2,'带预演')]:
 L.append(f"- {title}推理，去掉该组首次请求后 {st.median([r['ms'] for r in a if r['level']==l][1:]):.1f} ms。")
L+=['','## 逐项核对','','|物品|手型|高度 mm|静态|加预演|规则|验证|','|---|---|---:|---|---|---|---|']
with (out/'MotionRuntime-07.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('物品 手型 高度变化mm 静态千问 预演千问 预演规则 结果 静态输入 预演信息'.split())
 for r in p:
  v=[r[k] for k in ['item','grip','dz','static_pred','preview_pred','rule','result']]
  w.writerow(v+[r['static'],r['preview']]);L.append('|'+'|'.join(map(str,v))+'|')
L+=['','复跑需 Orin 既有 EdgeHarness 仿真资产与模型环境。先备份 results，依次运行 bash watch.sh prep、bash watch.sh predict、bash watch.sh truth。']
print('\n'.join(L[6:19]))
(out/'MotionRuntime-07.md').write_text('\n'.join(L),encoding='utf8')
z=out/'MotionRuntime-07.zip'
with zipfile.ZipFile(z,'w',8) as f:
 for k in ['*.py','*.sh','results/*.*']:
  for v in Path('.').glob(k):f.write(v)
 for k in ['md','csv']:
  v=out/('MotionRuntime-07.'+k);f.write(v,v.name)
assert zipfile.ZipFile(z).testzip() is None
