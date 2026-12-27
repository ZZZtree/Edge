# 纯视觉交接实验（Orin / MuJoCo）

实验入口独立于 Qt。左手取水平橙色圆柱，抬起后横移至交接区。右手闭合后上探 12 mm 再复位，单程 200 ms。通过检查才命令左手松手。独持复核和搬运前复核通过后，右手横移 60 mm。阶段暂停拍照，最多 10 次，不是连续监控。拒绝时终止仿真，不执行恢复动作。

## 输入边界

sight_probe.Rig 提供 480×300 的 45° 头部和左右腕部 RGB-D。sight.py 用颜色和深度反投影估计中段顶部及横向中位数。sight_gate.VisualGate 仅接收阶段、图像与固有标定。右腕深度变化用于辅助判断闭合，左腕只检查可用性。像素阈值依赖分辨率、光照、背景和位姿。没有接触力估计。轨迹生成仍使用预设物体尺寸和位置，关节仿真及碰撞保护保留。没有验证任意姿态、未知物体或实机。

sight_eval.py 单独计算物理标签。score 要求到达搬运末端、最近 200 个仿真步仅右手对指接触且无桌面接触、物体下端离桌超过 45 mm、物体中心横移超过 40 mm。score 与运行时放行分开，末端可能误拒。接触对照使用模拟器状态，实际部署不可用。

## 批次

- sg2、sg5 为初版视觉，sg3 为无持物反馈，sg4 为接触参考，sg6 为严格视觉，sg7 为仅静止阶段比对高度的修订版。所有策略都采图，耗时不用于比较策略速度。
- 共同工况为 390×49 mm 圆柱的 normal、left_miss、miss、source_drop、receiver_drop、black、partial。分别为正常、左/右未闭手、交接前/后强制开手、接手时全相机黑屏、闭合指令截断至 1810。partial 后数字是截断轨迹索引。head 和 wrist 分别清空头部、双腕图像与深度，不能替代自然遮挡。
- 初版在往返阶段要求升降各至少 2 mm、复位差不超过 5 mm，右腕有效深度变化超过 12 mm 的像素至少 3000。严格版按初版漏判把阈值调到 6000，并在左手放开后检查中段高度下降是否超过 9 mm。修订版只在独持和横移前使用这条附加规则，横移后保留基本离桌与横向位移检查。阈值使用本批数据调试，不能当作独立泛化评估。
- dual_data/sg*/runs.jsonl 包含各阶段测量值，npz 保存仿真状态快照。sight_report.py 输出 dual_data/sight.csv，continued_after_bad_hold 表示独持或搬运前接触参考不合格仍执行横移。离线复核用已记录视觉特征重算，不能等价于重新运行。

## 从 ~/Edge/DualRuntime 运行（Bash）

```bash
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
flock -n dualloop/worker.lock python3 -Bu -m dualloop.sight_eval "check_$(date +%s)" 390,normal,24.5,4 390,partial,24.5,4 390,miss,24.5,4
python3 -B -m unittest discover -s dualloop/tests
python3 -B -m dualloop.sight_report
```

每项为长度 mm、故障、半径 mm、策略编号 0 无反馈 / 1 初版视觉 / 2 接触 / 3 严格 / 4 修订。报告只读取原始批次 sg2 到 sg7。
## 本轮实测

49 次运行，含调参与重复工况。7 项配对中，五种持物异常仍继续搬运的次数依次为无反馈 5、接触 0、初版视觉 1、严格视觉 0。正常各通过，黑屏时两种视觉均拒绝、其余两种完成。半闭合升降 7.22/7.20 mm，正常 7.25/7.37 mm，单看跟随无法区分。严格版拦住半闭合，但在扩展测试中误拒 4 项实际已搬运成功的末态。修订版离线纠正四项，在线复跑 310 mm 一项，并新增 330/370 mm 两项正常均成功，370 mm 未闭合和半闭合均在释放前拦下。390×46 mm 在严格版松手后掉落，未继续搬运。270 次视觉检查，视觉判定 P50/P95 5.08/7.45 ms，三摄仿真渲染 78.83/234.88 ms。58 项单元测试通过。详见 dual_data/sight_summary.txt。
