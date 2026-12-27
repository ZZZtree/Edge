# Orin 双臂仿真
入口为 Orin 桌面 BrainDesk、CrowdDesk 或 StorageDesk 顶栏“双臂协作”。也可在图形终端执行 ~/Edge/DualRuntime/dualloop/open_dual.sh 。每次指令从界面布置初始状态运行，窗口播放仿真结果，未连接真机。按机器人自身左右描述。实验按钮 ±80 mm 扩展随机水平偏移，默认 ±30 mm。切换工装使用标称位置。

默认由观测给出同侧可用组合，Qwen3.5-9B Q4_K_M + Brain LoRA 用语法约束输出目标和并行或先后顺序。勾选“自主选手”只提供物体类别与左右位置，允许模型选错，执行前校验。前缀“只抓”会规范成“抓起”。模型由子进程按次启动，界面推理秒数不包含载入与渲染。仅提供结构化状态。位置修正直接使用仿真摆放偏移，不代表三摄实测。

例句
- 同时抓起绿罐和蓝盒
- 先拿起罐子然后提起盒子
- 把杆从左手传给右手
- 把绿罐收入抽屉再关上

bimanual_plan → bimanual.compile_plan → Journal 依赖节点 → 同步批次或单手节点 → 腕部平移修正及 MuJoCo 接触验证。并行两臂共用一个节点和物理时钟。持物过程中监测接触和触桌，复核抬升高度。滑落可中止，轻微下沉可补抬。交接、协作抬杆和抽屉由有限模板展开。固定同侧工作区，不含自动换臂、任意物品识别与通用运动规划。实验级文本检查不覆盖任意语言。

## 数据位置和版本
dual_data/runs.csv 由 python3 -B dualloop/dual_summary.py 离线汇总。各子目录 records.jsonl、planner.jsonl 及运行 ID 下的 result.json、replay.npz、journal.db（进入执行才创建）。GUI 记录在 dual_data/gui。原始日志保留各轮代码差异。
- cases1 为 12 对 ±30 mm，固定轨迹 5/12，重定位 12/12。独立物体是两件轻质仿真物，姿态保持不变。另有固定工装及单手、串行和拒绝测试。源文件版本见 cases1 目录及 cases2/src。
- cases2 为首次 ±80 mm，7/8，通过位置约束给出手侧组合。另测串行补抬及单抓。种子 107 在补抬时 IK 中断，后改为最多两次小步修正，复测%E9��过。
- cases3 与 cases4 不提供手侧候选。相同 12 条离线判分，旧提示 8/12，中性提示 11/12。失败为左蓝盒右绿罐时“请把蓝盒和绿罐一起拿起来”反配。相同 210–217 布局通过 4/8 → 7/8。提示和输入描述同时改变，无法单独归因。217 关节限位中止。
- cases5 的 501–508 布局和四种新表述未用于调整，8/8 计划合法，7/8 物理完成，504 当前轨迹越限。不能推断目标绝对不可达。不得把不同批次合并为总体成功率。
- Qt 离屏测试见 qt_test.log、qt_wide.log 以及 qt_test.png。默认和自主模式各播放 75 帧。GUI 每次重启模型，首请求约 5.2 秒，不能套用热请求数据。
- 复现最新留出测试时从本目录上一级运行下列命令，输出需使用新名称，测试期间关闭其他仿真。

```bash
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
tag="retry_$(date +%s)"
export DUAL_REQ_LOG="dual_data/$tag.jsonl" DUAL_STD_LOG="dualloop/dual_data/$tag.native"
flock -n dualloop/worker.lock python3 -Bu -m dualloop.dual_blind "$tag"
```
