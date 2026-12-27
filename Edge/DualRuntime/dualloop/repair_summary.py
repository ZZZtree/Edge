"""Compare audited, matched runs. python3 -m dualloop.rgb_rate_score NAME first."""
from .tidy import DATA
from statistics import mean
import json,csv
sources=dict(off='rgb_rate1',retry='rgb_recover2_retry',local='rgb_recover2_local',full='rgb_recover2')
out=DATA/'rgb_recover2'
rows=[]
report=['# 三摄 RGB 双臂整理 · 修补插队对照','','六个种子各两档扰动，同一桌六件全部达标才计成功。12 桌用于开发回归，不能推断未知物体泛化率。','',
'|方案|整桌 / 12|单件 / 72|平均仿真秒|平均墙钟秒|平均插队步骤毫秒|','|---|---:|---:|---:|---:|---:|']
for mode,source in sources.items():
    base=DATA/source
    batch=[]
    for a in csv.DictReader((base/'audit.csv').open()):
        r=json.loads((base/a['run']/'result.json').read_text())
        repairs=r.get('repairs',[])
        row=dict(mode=mode,seed=r['seed'],span=r['span'],run=a['run'],all_ok=int(a['ok']=='True'),
                 items=sum(int(a[k]) for k in ('p00','p01','p10','p11','t0','t1')),error=a['error'],
                 simulation_s=r['sim'],wall_s=r['wall'],repair_ms=round(sum(x['cost_ms'] for x in repairs),2),
                 repairs=' '.join(x['key']+'/'+x['action']+'/'+x['status'] for x in repairs))
        batch.append(row)
    assert {(a['seed'],a['span']) for a in batch}=={(s,d) for s in range(8201,8207) for d in (15,25)} and len(batch)==12
    rows.extend(sorted(batch,key=lambda r:(r['seed'],r['span'])))
    report.append('|'+mode+'|'+str(sum(r['all_ok'] for r in batch))+'|'+str(sum(r['items'] for r in batch))+'|'+
                  '|'.join(f"{mean(r[k] for r in batch):.2f}" for k in ('simulation_s','wall_s','repair_ms'))+'|')
with (out/'paired.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
report.extend(['','off 取原版同布局记录。retry 仅等待重拍。local 再加两帧轮廓确认与重算。full 另有长杆落区粗检、静置复核、接手再试提与短柱漏抓补取。短柱补取只在另跑的故障注入里触发。','',
'原版和 full 使用各自的 Qwen 规则结果。retry 与 local 使用 full 的逐请求原始回答，校验提示词后重跑物理仿真。无模型参与修补决策。墙钟不含语义推理，含提前中止的桌次与并行负载波动。插队计时含抓图和回调，不含恢复后正常任务与外层轨迹重算。','',
'控制依据为固定标定下的 RGB、初始轮廓与已发命令。最终评分单独使用仿真状态。完整运行按 45 mm、静止、触桌且脱手验收，中止运行按末段回放近似计单件。详见 paired.csv 和各目录 result.json。','',
'在 DualRuntime 目录使用 open_dual.sh 的环境。设 RGB_RECOVERY 为 off、retry、local 或 full，默认 full。用 python3 -Bu -m dualloop.rgb_rate 新目录名 生成%2012 桌，再运行 python3 -Bu -m dualloop.repair_ab 新目录名 retry local 生成两组消融。对每个目录执行 python3 -B -m dualloop.rgb_rate_score 目录名。'])
(out/'REPORT.md').write_text('\n'.join(report)+'\n')
print('\n'.join(report[:9]))
