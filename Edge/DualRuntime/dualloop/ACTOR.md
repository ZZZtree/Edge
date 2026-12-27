# Actor 抓取参数实验

入口为 ~/Edge/DualRuntime 下的 dualloop。仿真专用，未修改 Qt 默认逻辑。
单目标、左手、固定放置点。头部 RGB 提取长度、粗细和中心坐标。模型生成两组参数，按 Critic 分数降序预演，首次合格后执行。第二候选在首选成功时仅供离线对照。仿真验收使用接触和物体状态，不能等同于实机视觉判定。

## 复核现有记录

在工程根目录执行

```bash
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
python3 -B -m dualloop.actor_report
python3 -B -m dualloop.actor_audit
```

actor_pipeline.sh 包含搜索、采样、训练、评估。依赖已有 actor_pilot 和原始场景。此脚本会重写权重并跳过已存在的场景结果，重新训练不同配置时请隔离输出目录，避免混用历史结果。actor_audit 从 ONNX 重算候选并校验。actor_chunks 13165 对照双缓冲，actor_movie 13165 生成旧版单动作和新策略的对照视频。

## 结果

dual_data/actor_net/paired.csv 每行一个测试场景。fixed_same_mode 是按新模型首选手势取固定参数，21/30。fixed_two 为 FIXED[1] 和 FIXED[2] 中任一通过，26/30。actor_first 首选通过 29/30，实际执行验收同为 29/30。其他候选单独通过 12/30。14101 两次放置均超差，未执行。误差单位毫米。小样本，无真实机器人结论。
