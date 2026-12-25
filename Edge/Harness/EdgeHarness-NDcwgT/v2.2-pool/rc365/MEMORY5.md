# EdgeHarness 5.0 · 最小记忆闭环 01

仅用于现有 Orin 仿真工程。增量脚本放入 rc365，依赖现有 rig.py、Marvin、厨房资产、v23/env.sh 和本地 Qwen 服务。保留 4.0 Qt，不改模型权重。本实验数据在 memory5；复跑请在另一个工程副本使用空的 memory5 目录，以免混入历史记录。

从工程根目录按顺序运行以下命令。每个模式都是独立进程，原实验的三组对照并行运行，耗时会受负载影响。

```bash
for m in learn plain model feedback recall control stale; do
 bash v23/env.sh rc365/loop5.py "$m"
done
python3 rc365/review5.py
bash v23/env.sh rc365/loop5.py after
```

N 表示原位，F 前伸 220 mm，B 后移 220 mm。仿真注入纵深估计偏差，模型不接收偏差真值。失败后偏差由 MuJoCo 物体位置与滑台位置计算，非真实相机。脚本在失败后松手并重新观测，单次任务至多两次尝试。仅用箱体最小抬升超过 18 cm，且半秒保持期 100 次采样中至少 95 次双侧接触作为通过条件。双手为机器人左右侧接触，不要求每个手指都接触。每轮结束即停止仿真，不测试放置。质量、摩擦参数、初始位置和偏差可变，几何体相同。

learn 首次校准，写入经复核的策略。plain 不提供历史；model 提供历史但不纠正；feedback 提供失败历史与偏差校验；recall 增加按工位查 SQLite，测试不更新经验；control 验证工位隔离；stale 保留相同工位名、恢复正常标定。review5.py 离线隔离失效条目，after 重启后验证。learned.sqlite 为隔离前快照，memory.sqlite 为隔离后数据库。
日志中 plan.raw 是千问原始选择，physical.skill 是实际执行动作，override 记录纠正原因。settings 依次为偏差 m、质量 kg、初始偏移 m 和物体摩擦参数。视频为确定性重放，保持仿真时钟，未包含推理等待。
