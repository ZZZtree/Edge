import json,csv,sys,collections
from pathlib import Path
base=Path(__file__).parent/'dual_data'/sys.argv[1]
rows=list(csv.DictReader((base/'audit.csv').open()))
assert len(rows)==12 and len(set((r['seed'],r['span']) for r in rows))==12
lines=['# 纯 RGB 整理成功率复测','',
'六个新种子各配两档 XY 偏移范围，固定指令、固定目标区，使用同一程序。每桌实际运行三次类别规则推理并校验请求，随后以对应结果调用 Qt 同一执行函数，四个独立 MuJoCo 世界并行，不用于推理时延比较。种子成对复用。只含四根短柱和两根长杆，角度和相机标定固定。','',
'整桌要求 6/6、单件中心偏差不超过 45 mm、已脱手并稳定触桌。中止整桌计失败，已完成的物品以末帧和约 0.3 秒前的回放帧复核，未执行项计未完成。交接核验从 40 ms 采样回放中取试提、换手前、独持和续运关键帧检查接触手，只用于事后评分。','',
'|种子|范围 mm|规则|单件完成|整桌|中止或不达标原因|','|---|---:|---|---:|---|---|']
for r in sorted(rows,key=lambda a:(a['seed'],a['span'])):
    rec=json.load(open(base/r['run']/'result.json'))
    why=r['error'] or ' '.join(k+' '+str(d)+' mm' for k,(d,v) in rec['scores'].items() if not v)
    if r['error'].startswith('reobserve'):
        key=r['error'].split()[1]
        e=rec['events'][-1]
        print(r['seed'],key,e['rgb']['orange'],e['truth'][key],rec['obs'][key]['x'],rec['obs'][key]['y'])
    count=sum(int(r[k]) for k in ['p00','p01','p10','p11','t0','t1'])
    s=f"|{r['seed']}|{r['span']}|{''.join(rec['rules'].values())}|{count}/6|{r['ok']}|{why}|"
    lines.append(s);print(s)
(base/'REPORT.md').write_text('\n'.join(lines))
