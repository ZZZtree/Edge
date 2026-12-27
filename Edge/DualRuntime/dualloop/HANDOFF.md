# 无把手圆柱交接实验

Orin 桌面 Edge 未知物体双臂抓取仿真 → 圆柱传递 · 左交右。输入“左手把圆柱递给右手”。默认直径 49 mm，可选长度 390、350、310 mm。模拟右手未闭合用于检查释放门控。该入口使用仿真已知工装参数，不调用三摄或真机。

单个 10.5 g 自由圆柱，双臂从预抓高度初始化。rod_ik 根据原有握持示教生成轴向握点姿态。rod_trial 计算有限位的关节轨迹和手指开合。rod_handoff 复用 bimanual.execute 的 Journal 和资源租约，依次执行左手提起、横移 60 mm、双手接触验证、沿轴退出、右手移走。右手独立持有验证连续 500 ms 排除左侧本体接触，末 200 ms 验证对向接触，右手续运要求实测位移超过 40 mm。接触不保证接下来一定抓稳。失败停止仿真，不能自动恢复。rod_gui 使用 Qwen 识别交接方向，动作顺序为本地固定模板。

dual_data/transfer2 分组为 0 标称、1 右手不闭合、2 原位交接、3 长 350、4 长 310、5 直径 46、6 直径 52。310 mm 握点中心间距改为 250 mm 后通过。直径 46 mm 早接触失败，后续抬高等待位测试 transfer3 和 thin110、thin100、thin130 仍未通过，不在 Qt 可选范围。Qt 完整链路记录 gui/d7045703e4cc，包含回放、模型输出、状态与日志。

按 VISION.md 使用运行环境。在 ~/Edge/DualRuntime 下执行以下命令。
```sh
flock -n dualloop/worker.lock python3 -Bu -m dualloop.rod_handoff new_transfer
python3 -B dualloop/rod_check.py dualloop/dual_data/new_transfer/*
```
每次使用新目录名。现版直径 46 mm 使用调整后的等待高度，和 transfer2/5 有别。
