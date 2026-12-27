# DAG 后续动作约束实验

独立实验路径，沿用冻结的 Actor 和 Critic，未修改正式 UI、Qwen 或真实硬件入口。

## 同区收纳

future_zone.py 以种子 17100 至 17115 初始化两个物体。橙色先放，绿色后放。固定橙色中心，后续绿色目标沿基座 X 轴随机偏移 38 至 58 mm，另设远处目标。用 RGB 估计两个物体的大小，根据后续目标占用范围、22 mm 余量和移动代价，在橙色放置中心与 X 方向正负 30 mm 三种指令中排序。每个位置最多试两种手势，预演通过才执行。接受标准始终相对于原中心。绿色放完后再检查橙色是否仍在 45 mm 范围内。

为使对照可配对，按相同初始快照展开候选，复用相同前缀的物理分支，后一步必须从该分支的实际放置状态开始。不同策略的成功数来自物理分支的离线重放统计，并非每个策略独立计时。不能把重复使用的分支计作独立样本。
center、fixed_minus、fixed_plus、back、wrong 仅试一个位置。plain_safe、back_safe、wrong_safe 分别为居中优先、后续目标避让优先和故意输入反向需求的对照。均按第一步预演是否通过依次回退，禁止参考第二步结果。attempts 仅为第一节点的物理预演次数。eligible 要求橙色居中通过且绿色从初始场景单独预演可行。

## 指定姿态再抓

future_grip.py 以种子 17200 至 17211 将同一件橙色物体中转后以指定腕部偏航补偿重新抓取。forward 使用第一个可行中转点，back 针对下一次指定的偏航补偿检查抓取路径 IK 后选择。姿态为相对原始姿态正负 15 度。可达并不保证抓稳或放准。

## 运行

```bash
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bu -m dualloop.future_zone 17100 17116
python3 -Bu -m dualloop.future_grip
python3 -Bu -m dualloop.future_solo
python3 -B -m dualloop.future_report
```

结果在 dualloop/dual_data/future_{zone,grip,solo}_v1 下，已生成的 zone、grip 场景默认跳过。改变策略后应使用新目录。最终报表由 future_report 生成。感知来自头部 RGB，是否通过%E7�� MuJoCo 状态及接触判定。
