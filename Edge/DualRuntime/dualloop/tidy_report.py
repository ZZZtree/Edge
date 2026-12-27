from .tidy import DATA,json
from .tidy_audit import audit
import csv
s=['# 台面连续整理 · Orin MuJoCo','',
'目标区以物体质心到指定点的平面距离计分，无实体盒壁。并行取放左蓝右绿各一件，第二轮再取放一对，随后两根长杆分别从右递左、左递右。3 件场景只有第一对及右递左。运行期间同一物理世界，不修改物体状态。交接以三摄阶段检查决定释放，触点仅用于回放独立审计。短件按已知坐标执行。已知物体位置与类别，非开放世界识别。','',
'六件组在固定两根长杆的条件下，仅随机短件初始位置 ±12 mm。42、87、204 为配对测试，735 将两个短柱替换为长方体。桌面接触使用滚动摩擦；最早未加时有滚离目标情况，见 tidy0.log。tidy1.log 是全物体摩擦试验，抓手释放异常。tidy2.log 开始限定桌面。','',
'正常结束时要求所有物体脱手、接触桌面、300 ms 位移小于 3 mm，额外报告 45 mm 和 30 mm 标准。回放每 40 ms 取样，审计关键帧的接触手和落桌状态，不能证明所有中间时刻均稳定。墙钟不含建模与模型启动。','',
'|运行|仿真秒|墙钟秒|最大偏差 mm|30 mm 内件数|45 mm 全通过|换手关键帧|',
'|---|---:|---:|---:|---:|---|---|']
rows=[]
for gp in ('tidy3','tidy4','tidy5','tidy6','tidy7','tidy8'):
    for p in sorted((DATA/gp).glob('*/result.json')):
        row=audit(p.parent)
        s.append('|{run}|{sim:.2f}|{wall}|{max_mm}|{within30}/{n}|{complete45}|{verified}|'.format(**row))
        rows.append(row)
s+=['','tidy3、tidy4 为无落点纠偏对照。tidy5 以交接物体在桌面、续运后的视觉中位 X 差值做限幅纠偏。tidy6 在已知物品清单下独立测试千问分配目标侧，仅支持匹配预设动作图后执行。重复布局不计作新样本。']
for r in map(json.loads,(DATA/'tidy6/plan.jsonl').open()):
    s.append(f"- 顺序种子 {r['seed']} 模型输出 {r['code']}，符合目标 {r['valid']}")
s+=['','tidy7 保留整理目标，每次只询问一件的目标侧，模型直接输出左或右。每组 6 次推理。仅第一条匹配预设图的方案进入复跑。']
for r in map(json.loads,(DATA/'tidy7/plan.jsonl').open()):
    s.append(f"- 顺序种子 {r['seed']} 模型输出 {r['code']}，符合目标 {r['valid']}")
s+=['','tidy8 按类别提取左、右、换规则，程序结合初始侧计算目标。三次重复同一指令，改变清单顺序，不是独立语义样本。']
for r in map(json.loads,(DATA/'tidy8/plan.jsonl').open()):
    s.append(f"- 顺序种子 {r['seed']} 输出 {r['mapping']}，符合目标 {r['valid']}")
(DATA/'TIDY.md').write_text('\n'.join(s))
with (DATA/'tidy_results.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
