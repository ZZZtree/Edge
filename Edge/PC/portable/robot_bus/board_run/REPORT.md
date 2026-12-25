# Jetson AGX Orin 端侧仿真复测
## 环境和结论
Ubuntu 22.04 ARM64，ROS 2 Humble Fast DDS，MuJoCo 3.3.7 EGL，Qwen3.5 9B，经原 EdgeHarness backend。保留 ~/portable/motion/marvin.py，用 robot_bus/overlay 适配 scene 参数及相机字段。未控制真机。以下为不同实验，不能累加收益。原工程默认执行入口没有切换到 ROS 2。
## 九项结果
1. ROS 2。板端生成的三视角 RGB-D 静帧轮换，共90 Hz，每轮180帧，每帧840 KB，模拟17 ms回调，半程150 ms断流。board_ros.log 的模式0、1、2分别为可靠深度20、可靠深度1、尽力深度1加50 ms寿命。各两轮的帧龄 P99 均值347.82、11.40、11.39 ms。后两者相近。可靠深度1减少积压，总处理142降到116，但50 ms内处理8升至116。生命周期发布节点与订阅节点同进程，多线程执行器。Action单独回放，非法序列拒绝、完成6阶段、中断成功，取消样例反馈只见D，未保证反馈完整。
2. Jetson DMA-BUF。通用 DRM 映射路径失败，改用 NvBufSurface、SCM_RIGHTS、跨进程导入、CPU同步和逐行比对，480000字节深度图通过。RGBA容器用于承载原始浮点字节，仍有初次写入。无 /dev/video*，未验证真实UVC/V4L2和CUDA互操作。
3. IPC。360帧每轮，原Windows仿真静帧，Unix流式套接字与共享内存四槽SPSC、eventfd、epoll、文件描述符传递组合，3轮中位2847.02和6965.93 MB/s。热缓存微基准，未分离各优化，不能外推到摄像头带宽。
4. 原stream双缓冲。100 Hz，20段，每段50点，150 ms模拟生成，两轮均值13.013降至10.156秒，等待3.009降至0.153秒。原MuJoCo测试3 ms注入，3次平均417.23降至358.24 ms。验证版本及偏移，未验证自适应预取或完整轨迹接缝。
5. Linux。1 ms目标周期，2000次、两轮，周期绝对误差P99均值依次为62.04、5.73、3.26微秒，分别为按上次唤醒重设、固定起点绝对时间、增加绑核。mlockall成功，SCHED_FIFO返回-1，未获得硬实时证据。计时期间存在其他计算负载。
6. 时间同步。板端MuJoCo轨迹模拟三摄与关节采样抖动，增加20 ms等待，8 ms窗口和插值。视角跨度P95由36降至6 ms，参考帧年龄17.75升至36 ms，可用106降至95组，共107组。
7. Brain。31条新推理按原match判24条符合任务，右移3/6。中位首token 142.60 ms，完整373.59 ms。四组固定搬运任务，手型均由几何模块建议，完整输出须通过动作和手型校验才调用原参数化抓取，意图组只在判搬时展开固定模板。1/4到2/4，样本少且全为正例。8379101从BDLXH拒绝变为成功，8379401均成功，8379300试提失败，8379615路径求解失败。合格候选独立提交仿真并审计。无在线改写权重。
8. 运动执行通过资源互斥、超时、依赖阻断、打断恢复测试。80 ms时间戳监视检测断流，深度1恢复发布后第21帧查询正常，深度20仍异常。仅消息新鲜度，非进程重启。
9. RSI。36例横放圆柱，每种尺寸6例。板端观测与原数据均有差异，按相同种子重新取图，历史来自原Windows其余五个尺寸，未使用目标尺寸。直降与排序各最多三候选，视觉通过且物理审计通过才计成功。16/36和18/36，新增3丢1。30、52、70度分别11/12、6/12、1/12。这里是预演，无实时模型。408条历史库未用于本组。
## 文件
日志在 robot_bus/orin，含 native、bridge、intent、replay、board_ros、ipc、sync、timing、dma。motion.json 与 action.log 位于 robot_bus。代码为现有 portable 的增量快照，需已有模型和仿真依赖。运行前在 ~/portable 下 source robot_bus/env.sh，再 export PYTHONPATH="$PWD/robot_bus/overlay:$PYTHONPATH"。使用 python3 robot_bus/orin/check.py 复跑仿真，bridge.py 和 intent.py 会加载模型，各自单独运行。ROS 编译用独立终端在 robot_bus 下 bash ros.sh，板端帧在 orin 目录，进入该目录运行 bash bench.sh 构建目录绝对路径。nv.cpp 使用 Jetson Multimedia API 头文件并链接 -lnvbufsurface。复跑前备份日志。
