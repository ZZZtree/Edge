from pathlib import Path
import json,csv,statistics
root=Path(__file__).resolve().parent/'dual_data'
def load(name):
    return {r['spec']:r for r in map(json.loads,(root/name/'rows.jsonl').open())}
a,b,c=map(load,['lt1','correct1','correct2'])
assert a.keys()==b.keys() and len(c)==8
d={k:c.get(k,r) for k,r in b.items()}
new={k:r for k,r in c.items() if k not in a}
lines=['# Orin 三摄视觉长任务对照','',
'左手抓取与递送 → 右手试提 → 左手释放 → 右手续运 60 mm → 下放撤手 → 静止复核。MuJoCo 同一世界连续运行，固定橙色水平圆柱。场景参数为长度、直径、初始 X、左手递送距离，单位 mm。目标中心 (X, −60)。',
'相机 45° 头部加左右腕。轨迹生成使用已知场景参数。视觉负责阶段检查与位置修正，独立仿真标签检查接手后有无对指接触、是否离桌及真实落点。批次直接调用 Qt 底层实验函数，未逐例调用语言模型。完成要求视觉通过、续运实测超过 40 mm 且稳定持物、最终脱手触桌、偏差 ≤30 mm、300 ms 位移 <3 mm。','',
'基线为未纠偏的长任务。第一版增加有界的视觉横向修正、降低释放高度、桌面点云复核。第二版限制内移量，并在全高度 IK 失败时只求需要的下放区间。修订结果使用第一版中路径不变的 12 组及第二版复跑的 4 组，另报新增组合。多项改动共同生效，不能归因于单一模块。','',
'|批次|组数|续运评分通过|视觉放行|完整通过|误放行|墙钟中位数 s|','|---|---:|---:|---:|---:|---:|---:|']
out=[]
for name,batch in [('基线',a),('第一次纠偏',b),('修订后',d),('新增组合',new)]:
    rows=list(batch.values())
    line=[name,len(rows),sum(bool(r.get('carry_score')) for r in rows),sum(r['ok'] for r in rows),sum(r['ok'] and r['score'] for r in rows),sum(r['ok'] and not r['score'] for r in rows),round(statistics.median(r['wall_s'] for r in rows),2)]
    print(line)
    lines.append('|'+'|'.join(map(str,line))+'|')
    for k,r in batch.items():
        out.append(dict(batch=name,spec=k,carry=r.get('carry_score'),vision=r['ok'],score=r['score'],stage=r.get('halt') or r.get('error') or 'done',error_mm=r.get('landing_mm') if any(e['stage']=='placed' for e in r.get('events',[])) else None,wall_s=r['wall_s']))
        if name in ('修订后','新增组合') and not (r['ok'] and r['score']):print(out[-1])
lines+=['','逐项见 long_summary.csv。lt1、correct1、correct2 目录中按参数保存 result.json 和 replay.npz。对照只包含这组仿真，不涵盖未知物体或真机。']
(root/'LONG.md').write_text('\n'.join(lines))
with (root/'long_summary.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
