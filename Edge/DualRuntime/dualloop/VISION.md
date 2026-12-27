# Orin 双臂三摄定位实验

从 BrainDesk 顶栏进入双臂协作，在绿罐 + 蓝盒场景选择角度。默认光心取自模型头部 RealSense RGB，俯角 45°。30°、60° 与它同光心，90° 单独移到桌面上空。偏航与滚转可调。勾选新几何体使用随机尺寸平顶长块与圆头棒，勾选 T 块 + 线轴使用组合碰撞体。输入“两件都拿起来”。每次重建场景，重播区显示仿真，三张采集图依次为头部、左腕和右腕。仅双物体场景走三摄定位，交接工装和抽屉仍走原流程。

## 分工和边界
- rgbd_rig.py 运动到观察位，用仿真头部透视相机和两个实际绑定腕关节的相机采集。内外参取自模拟器，假设已标定。深度反投影到机器人基坐标。RGB 用于展示，定位仅用深度。采集后返回起点，增加 1.86 秒仿真时长。没有运动中连续更新目标。
- rgbd_local.py 在桌面范围提取高于支撑面的连通点，估计平顶矩形或曲面主轴。由支撑面噪声选择平面判别阈值。平顶优先头部，曲面融合三摄。若有可用腕部估计且偏差超过 12 mm 则中止。腕部缺失时不能保证校验。不提供自标定。
- 位移计算只依赖测量值与两种示教抓取的参考位置。场景物体真值用于离线评分，仿真接触和高度仍用于执行检查。沿用两种手势和示教朝向，不按估计角度实时旋腕。每侧一个物品，整体一平一曲，类别代号沿用盒、罐。没有任意类别语义识别。
- rgbd_run.py 在 Qt 调用本地 Qwen3.5-9B + LoRA。批量仿真直接使用两侧同时抬起的请求，以便隔离定位和动作效果。Qt 冒烟见 visionqt.log 和 compoundqt.log。早期三组 Qt 测试各播放 122 帧，终版定位变更另做回归。
- 数据在 dual_data。eye1 初测，eye2 六布局四角度，eye3/4 同种子标定拦截前后，eye5 随机新尺寸，eye6 组合物体。eye7 单俯视回归问题已保留，eye8/9/10 为定位复核。偏差测试只做定位，未将人为错误参数�%B8�发动作。正常带噪试验使用 0.6 mm 深度噪声标准差及 4% 随机失效深度，头部俯角、偏航、滚转同时变化。平面误差为两物体水平欧氏误差均值。物理通过需两手末端均有稳定对向接触且物体离桌 90–110 mm。
- 复现时从 ~/Edge/DualRuntime 使用 DUAL.md 的环境配置并运行下列命令，目录名不可重复。

```bash
flock -n dualloop/worker.lock python3 -Bu -m dualloop.rgbd_eval repeat_angles 700 706 90 30 45 60
flock -n dualloop/worker.lock python3 -Bu -m dualloop.rgbd_stress repeat_sizes 900
flock -n dualloop/worker.lock python3 -Bu -m dualloop.rgbd_stress repeat_shapes 1000 --compound
python3 -B dualloop/rgbd_summary.py
```

汇总脚本读取原批次 eye1–eye10。vision.csv 中 lift 空值表示未执行或未通过，请结合 reason 和批次看。