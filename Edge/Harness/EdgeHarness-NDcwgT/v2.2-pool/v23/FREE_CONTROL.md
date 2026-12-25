# EdgeHarness v2.3 自由操作扩展

运行位置为 Orin 的 ~/EdgeHarness-NDcwgT/v2.2-pool，以下命令均从该目录启动。每次使用新的运行名。原有 stack.py 和堆叠场景保留。此入口只控制 MuJoCo 模拟器，使用现有 G 调度、模型、渲染和传感器压力进程。每次启动创建新场景。任务名是命令行参数，未开放自由语音。

## 直接调用

~~~bash
cd ~/EdgeHarness-NDcwgT/v2.2-pool
python3 v23/free_monitor.py demo_xy paced place --item 2 --xy .55 .01 --novel
python3 v23/free_monitor.py demo_open paced open
python3 v23/free_monitor.py demo_store paced store --item 2
python3 v23/free_monitor.py demo_cross paced tray --tray 0 --polygon v23/custom.json --cross
~~~

- place 使用世界坐标，单位米。进深 X 在 0.53 到 0.65 之间，横向 Y 在 -1.39 到 0.47 之间。高度由支撑面决定。以上是外界限，托盘、其他物体、菜单板附近另有保守禁放区。范围检查不保证全路径无碰撞。默认 seed=1，--seed 可变更摆放和摩擦。
- store 先双手接触把手，拉开无电机的抽屉，按开度修正落点，将 --item 指定的物体放入抽屉，其余按编号依次进两个托盘。0 为圆罐，1 为纸盒，2 为八角罐或自定义包装。这是按指定物体分区，物体语义由调用者提供。
- --polygon 接受以米表示的 3 到 64 个 XY 顶点，替换 2 号物体。MuJoCo 用凸包进行碰撞，挤出高度 160 mm。夹持器根据仿真碰撞几何估计当前世界包围盒、抓取中心与高度，仍用既有双手闭合手势。接受尺寸 X 140–210、Y 145–175、Z 145–175 mm。未实现相机点云识别、任意姿态抓取和凹形抓取。新场景增加了进深滑轨，圆罐与网格采用四维接触以抑制自转，未进行实物标定。
- 每段运行 2400 步，控制目标 200 Hz。搬运沿用 cleanup.Carry 的 28 mm 水平、9 mm 高度、8 mm 其他物体和杂物位移限制，检查双侧接触和松手。该组标准与 stack.py 的堆叠验收标准不同。

## 外部障碍输入

~~~bash
python3 v23/free_monitor.py demo_live paced tray --item 2 --live
# 在 Orin 的另一终端，从同一项目目录向运行中的仿真发消息
python3 v23/feed.py v23/demo_live .59 -.72
python3 v23/feed.py v23/demo_live 1.50 -.72
~~~

--cross 使用预设横穿轨迹。--live 通过本机 Unix 数据报套接字接收单个障碍物中心坐标，每步最多读 8 条，保留最后位置。模拟障碍为半径 50 mm、高度中心 0.11 m 的球。横移阶段发现前方走廊占用时保持当前轨迹点，释放后继续。最多等 90 步，超时、放置阶段受阻或检测到接触会中止仿真。该机制没有预测绕行、传感器失联保护或全机械臂安全保证，不能用于真机防撞。

## 复核

~~~bash
bash v23/env.sh v23/check_free.py
python3 v23/free_metrics.py freeXY freeCross freeStore freeGuard
~~~

steps.json 给出每段落点、接触和控制间隔，*.timing 是控制时间序列，*.load 是传感器统计，*.npy 是关节位置，*.png 是动作末帧。freeXY、freeCross 采用 free_initial.py，freeStore 启动于实时输入扩展之前，freeGuard 使用扩展后的 free.py。初版与扩展版的等待实现不同。结果仅代表给定种子的单次仿真。

## 2026-12-19 实测

|运行|实测结果|
|---|---|
|freeXY|自定义切角包装，目标 (0.550, 0.010) m，水平偏差 0.429 mm|
|freeStore|拉开 489.97 mm，501 步双侧接触。八角罐入抽屉、圆罐及纸盒入托盘，偏差分别为 0.437、15.831、5.286 mm。最后开度 490.38 mm|
|freeGuard|自定义轮廓从 JSON 载入。障碍物进入通道，停等 54 步即 270 ms，记录接触 0 次，偏差 0.440 mm|
|check_free.py|物理单测通过本机数据报在第 1140 步注入障碍，1180 步清除，等待 40 步，偏差 0.426 mm。四种非法位置被拒绝|

收纳四段同步匹配 11520/11520，最长控制间隔 9.26 ms。freeGuard 同步匹配 2876/2880，最长控制间隔 15.136 ms。均存在超过 5 ms 控制周期的尖峰。等待时长为物理步数乘 5 ms。红球是外部障碍物，停用时停在工作区外。运行日志请参考 free_metrics.csv。
