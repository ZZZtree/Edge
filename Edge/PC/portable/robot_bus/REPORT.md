# Brain / MotionRuntime 九项技术核验
## 范围与版本
原项目 portable。Windows 运行 MuJoCo 4.2.0、motion/runtime.py、motion_test.py、angle_rsi.py、brain_stack.py。新增 robot_bus 测试代码。Ubuntu 22.04 WSL2 x86_64 运行 ROS 2 Humble、Fast DDS、C++17、Linux IPC，使用同一仿真的三路 400×300 RGB 加 float32 深度快照。仅回放，未接管默认动作链路。板端已识别 Jetson AGX Orin、ROS Humble、EdgeHarness 后端及 ~/portable，传入部分仿真脚本及历史数据。板端 motion/marvin.py 构造函数不支持 scene 参数，之后 SSH 无法恢复。未改板端旧 Marvin 接口，未实机控制，未在板端重新跑模型。原工程与新增实验不可混写。
## 实测
1. ROS 2。新增 rclcpp 生命周期发布节点、独立订阅回调组、三线程执行器、状态服务和自定义 Playback Action 测试。每轮发 180 帧，三视角轮换约 90 Hz，回调睡眠 17 ms，半程停发 150 ms。按 0、1、2、2、1、0 跑，0 为 Reliable 深度20，1 为 Reliable 深度1，2 为 Best Effort 深度1加50 ms Lifespan。Deadline 100 ms，自动 Liveliness。P99 从消息发布前到回调开始，分别 341/334、11.2/14.6、12.4/15.8 ms。每轮小于等于50 ms 的帧分别 8/180、110或118/180、110或118/180。浅队列牺牲处理总数，后两组没体现可靠性差异。没有测网络重传、四节点分布式隔离或单独 Executor 收益。Action 使用历史动作码和仿真阶段时长，验证拒绝、反馈、完成与取消，不连接真实关节。
2. 设备采集。无 /dev/video*。WSL 虚拟 DRM 缓冲导出 DMA-BUF，mmap 与 DMA_BUF_IOCTL_SYNC，同步后用 SCM_RIGHTS 传递给子进程，逐行验证 480000 字节深度数据。验证共享能力，未测真实 UVC、V4L2 队列、CUDA 导入或零拷贝收益。
3. 进程通信。AF_UNIX 流式传输对照 shm_open、mmap、SCM_RIGHTS、eventfd、epoll、4槽缓存行对齐 SPSC。360×840000 字节每轮，逐帧比对，三次中位 9974.5 对 27168.1 MB/s。约 2.72 倍，仅热缓存本机吞吐。仍有生产者复制，读取侧忙等与通知开销未独立消融，无降低 CPU 或上下文切换的结论。
4. 动作分块。原 stream 每块50点，100 Hz 模拟消费、20块、150 ms 注入延时，两次均值 13.019→10.164 s，等待 3.010→0.153 s。另在原 MuJoCo motion_test 注入3 ms时三次平均 238.63→167.19 ms。已测版本拒绝，源码检查版本和偏移，未证明历史耗时预测与轨迹接缝全校验。
5. 周期。WSL 1 ms 周期，每轮2000次。按上次实际唤醒重设目标累计漂移 127.53–134.61 ms，固定起点绝对周期 0.064 ms 左右，间隔绝对误差 P99 从107–118降至55–67 μs。绑核后82–83 μs。mlockall 成功，SCHED_FIFO 返回 -1。仅唤醒微基准，非实时控制保证。
6. 同步。取真实仿真轨迹，模拟臂200 Hz、手100 Hz、三视角约30 Hz及传输抖动。固定多等20 ms，8 ms窗口过滤并插值。P95 视角跨度36→6 ms，最大关节误差的P95为0.01014→0.000262 rad，但可用组106→95（共107），参考帧年龄P95 17.75→36 ms。包含筛选效应。
7. 决策与执行。原 language.jsonl 经 decode/match 复核24/31符合目标动作格式，右移仅3/6，未重新推理。motion_test 通过优先级、资源冲突串行化、截止时间、依赖阻断、环检测、旧分块拒绝、打断返回。并行左右臂独立用例仿真时间约减半，不代表墙钟提速。
8. 故障。新增基于消息源时间戳的80 ms状态过期监视，注入150 ms断流。深度1四轮均检测并在恢复发布后的第21帧查询正常，深度20两轮查询仍过期。只检测消息新鲜度，未实现进程重启、设备恢复。原抓取失败时重选候选。
9. RSI。重新执行36个种子，逐尺寸留出，仅用其余30场景打分，首次相同，最多再试两次。原顺序14，排序15，新增2丢失1。30° 11/12，52° 3/12，70° 1/12。共408条历史记录为另一套经验库，非此轮排序训练集。无充分证据证明显著提升。仅横放圆柱。
## 复现
将 robot_bus 置于原 portable 下，项目根加入 PYTHONPATH，运行 python robot_bus/verify.py、timing.py、sync.py。Linux 在 robot_bus 内运行 bash ros.sh、python3 dma.py、g++ -O2 -std=c++17 ipc.cpp -o /tmp/portable_ipc，运行生成程序无参数测通信，参数0至3依次测周期策略。保留原始日志，重跑请使用副本。
