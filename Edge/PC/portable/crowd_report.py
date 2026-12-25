from pathlib import Path
import csv,json,collections
out=Path('results/crowd')
def load(name):
 return list(map(json.loads,(out/name).read_text(encoding='utf8').splitlines()))
rows=load('dense27.jsonl')
ideal=load('ideal27.jsonl')
extra={r['seed']:r['result'] for r in load('extra.jsonl')}
assert len(rows)==len(ideal)==27 and len(extra)==16
keys=['dense_base','dense_new','solo_new','oracle','union']
names=['六物体收纳基线','六物体重排','单物体重排','六物体初始真值＋重排','六物体基线后补搜']
for i,r in enumerate(rows):
 assert i==r['seed']==ideal[i]['seed']
 r['oracle']=ideal[i]['result'];r['union']=extra.get(i,r['dense_base'])
with (out/'逐任务对照.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['种子','目标ID','任务','X mm','Y mm','角度 °']+names+['基线候选数','重排候选数','追加候选数'])
 for r in rows:w.writerow([r['seed'],r['target'],r['action'],*r['objects'][str(r['target'])],*[r[k]['stage'] for k in keys],len(r['dense_base']['trace']),len(r['dense_new']['trace']),len(extra.get(r['seed'],{'trace':[]})['trace'])])
with (out/'六物体实验.md').open('w',encoding='utf8') as f:
 def p(s):print(s,file=f)
 p("""# Marvin 六物体桌面操作实验

Orin 上打开 BrainDesk 六物体随机测试。点击随机并执行，或输入种子 0–26，选择原策略、重排、补搜。单物体开关保留容器和目标位姿。勾选连续随机测试会在当前轮结束后自动换场，点击停止可退出。每轮重置场景，测试单目标的一条动作链，不代表一次性整理六件物品。

## 结果

|动作|样本|"""+"|".join(names)+"|")
 p("|---|---:|---:|---:|---:|---:|---:|")
 for action in ['抬升','右移','入盒','上盘','立放','总计']:
  s=[r for r in rows if r['action']==action or action=='总计']
  p('|'+action+'|'+str(len(s))+'|'+'|'.join(str(sum(r[k]['ok'] for r in s)) for k in keys)+'|')
 p("""
## 如何解释结果

- 每件物体各有抬升、右移、入盒和上盘各一次，杯子额外立放三次，组合随机打乱。目标从工作区中部偏左抽取，干扰物在更宽的范围随机摆放。各物体水平摆放，边界框至少间隔 10 mm。托盘和盒子在右侧小范围随机移动。没有测试堆压、叠放或完全遮挡。
- 目标 ID 对应 103 饮料罐、101 细柱、105 带把手杯子、5 方盒、102 红圆柱、106 青色短罐。模型包含多个不同尺寸的圆柱、一个方盒和带把手的实心杯代理。没有未知类别识别。目标由测试器指定，运动层通过仿真目标颜色隔离做三视角观测。容器几何已知，物理审计使用真值。本轮不包含千问推理。
- 基线模拟收纳窗口的抓取候选，对抬升和右移也用这套候选。重排最多 7 个候选，加入轴向对齐、历史经验和斜向候选并调整优先级。这是组合对比，不能把退化单独归因于 RSI。基线成功但重排失败的 17、20、22 三组，其成功方案均被截出重排列表。种子 14 靠轴向对齐获救。补搜只在基线失败的 16 组另跑重排列表中的新增候选，沿用原成功结果，新增 43 次候选尝试，额外通过第 14 组。它的计算预算更高。
- 同一重排策略，从单物体 14/27 降至六物体 9/27。移除其他物品后恢复成功的种子为 16、17、19、21、22。密度改变同时影响视觉、碰撞和接触仿真，不可将差额都归因于遮挡。只替换初始位姿和尺寸为真值，后续视觉检查不变，得到 10/27，救回 2、16、20，损失 9、10。初始真值不能保证成功。
- 基线 16 次失败中，13 次没有一条抓取或持物运动通过验收，另外 3 次进入放置阶段。grasp 包含 IK、碰撞、试提、搬运及物理审计失败，placement 表示存在通过的抓取，但最终放置或旁物检查没过。逐条原因见 trace 和 post。统计按任务，不按候选。日志中 ok 仍需 audit 为真。
- 抬升目标 100 mm，右移是在抬升后右移 100 mm。入盒和上盘验收边界、接触支撑和速度，入盒要求质心低于盒沿，允许物体局部高出。立放要求杯身长轴向上。旁物检查基于回放采样位置相对初始中心的最大位移，超过 5 mm 判失败，不排除采样之间的短暂触碰或原地旋转。重排通过的 9 组最大采样位移约 0.96 mm。
- Windows 同种子基线 9/27、重排 7/27、移除干扰 16/27、初始真值 11/27。不同 MuJoCo 版本及渲染环境会导致结果变化，不合并平台统计。小样本只用于定位瓶颈。下一步建议优先保留可行候选、为搬运路径引入障碍距离检查，并单独验证放置前物体相对手掌的漂移。

## 文件

dense27.jsonl、ideal27.jsonl、extra.jsonl 来自 Orin。PC 数据单独带 pc 或 oracle 后缀。视频使用 Orin 上重排策略实际通过的五段关节和物体轨迹，在本地用同源模型渲染，24 帧每秒，含终帧停留，不能用作实时性能证据。代码依赖已有 portable 工程及相应 MuJoCo 环境。
""")
