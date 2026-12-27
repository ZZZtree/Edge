# 双向状态传递实验

MuJoCo 单臂左手、两个物体、四个搬运动作。前两步分别将物体放至中转区，后两步分别从中转区搬运。按物体写依赖生成 0→2 和 1→3，串行执行。前驱失败只阻塞相应后继。使用已有 Actor + Critic，不更新权重。未改 Qt 默认入口。

## 从工程根目录复现

```bash
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -Bu -m dualloop.bidir_probe
python3 -Bu -m dualloop.bidir 16100 16120
python3 -B -m dualloop.bidir_audit
python3 -B -m dualloop.bidir_video 16103
```

dualloop/dual_data/bidir_v1 保存原始记录。连续实验跳过已有记录。修改策略后需在 bidir_probe.py 指定新输出目录，避免复用旧结果。审计依赖上次 actor_chain 的 12 份 actor_rgb 参照。视频使用固定案例 16101 或 16103，按动作阶段同步，失败节点冻结。回放前核对已选动作重新执行的落点误差。

## 四组开关

- A0 原有 RGB 重定位，未检测到目标时依据初始尺寸与上一步目标区域在新图中重找。
- A1 由轮廓反投影估计位置、拟合主轴、沿用上一步尺寸。对实际中心相对预期的偏差直接更新抓点，手腕偏航补偿限幅 ±18°。
- A2 在中转预演后，对副本图像执行下一节点的可见性与抓取路径 IK 检查。若首个成功方案不满足且仍有候选额度，复用手势、调整放置指令。两个中转区分别尝试 (+31,+17) 和 (0,+32) 毫米，仍按原目标验收。找不到改善则保留已合格的原动作。
- A3 同时启用 A1 和 A2。后向检查属于软约束，不保证下一次的抓取和搬运成功。

单节点最多两次物理预演，后向检查另算。每次合格后在原世界执行。全链通过要求四节点均通过且最终两物体均在目标半径 45 mm 内。抓取结果检查使用物理状态及接触，模型观测来自头部 RGB。实际独立样本为 20 个场景，前 12 个复测，后 8 个新增。solo 为标准起点下的独立物理预演，后两步物体居中且姿态归零。独立失败仅表示给定候选预算下未通过。节点完成率包含阻塞节点。墙钟时间含仿真、检查和预演，不含场景初始化，受并发负载和提前失败影响。
