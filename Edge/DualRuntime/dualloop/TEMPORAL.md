# 时序策略原型

Orin / MuJoCo 实验分支，未切换 Qt、真实设备或 Qwen。网络负责双物体收纳中首件物体的放置决策，原抓取网络决定抓取手势和七维参数。保留物理预演、失败位置屏蔽、第二步 RGB 重新观测和末态双物体验收。输出沿基座 X 的 0、−30、+30 mm 三个候选分数，未学习连续关节轨迹。

## 数据与模型

- 从旧 future_zone_v1 的 17100 到 17115 读取两步结果，由 temporal_rgb 重新获取初始头部 RGB 的几何观测。16 个布局 × 3 种后续目标 × 3 个放置分支。加入一次失败后重试的上下文，未把重复使用的分支算成独立实验。
- 2400 个合成决策仅用于模仿规则。监督的 Critic 使用已记录的仿真两步成败，不把合成决策当作物理成功。
- 5 个 token 代表两个物体、当前放置目标、后续相对目标、失败位置和原因的汇总。单层三头自注意力、共享编码、策略分类头与两步成败评分头。训练使用交叉熵和掩码二分类损失。联合策略直接加两头的原始分数。未训练强化学习或逐帧记忆。输入不含真实物体姿态、未来结果或规则选择。
- 17300 到 17311 用于冻结后测试。前六个与旧间距范围一致，后六个间距是 30、34、36、66、75、88 mm。每布局测试邻近两侧及远处。相同物理前缀共用分支。首件最多三个位置，每个位置最多两种抓取方案。失败不执行，首个合格位置提交。第二步后两物体都须符合原 45 mm 范围。使用仿真接触与位姿验收。
- no_history 仍保留硬性禁止重复失败选项。no_future 把未来目标 token 的输入清零。previews 为第一步实际需要的预演次数。直接在线仿真由 temporal_live 独立运行六次，再由 temporal_report 逐项比较选择轨迹和最终成败。

## 运行命令

在 ~/Edge/DualRuntime 执行。已有输出目录请另存后再做不同配置实验，避免复用旧数据。

```bash
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
mkdir -p dualloop/dual_data/temporal_v1
python3 -B -m dualloop.temporal_rgb
python3 -B -m dualloop.temporal_train
python3 -B -m dualloop.temporal_trials 17300 17312
python3 -B -m dualloop.temporal_live
python3 -B -m dualloop.temporal_report final
```
