# EdgeHarness 1.7 · 端侧多模型实时性实验

在 Jetson AGX Orin 64 GB 上，MuJoCo 桌面仿真与 Qwen 3.5 9B Q4_K_M、YOLOX-S TensorRT 和 Vosk 共同运行。项目以视觉任务的 33 ms 截止时间为首要指标，同时记录语言延迟、物理预测、整机 GPU、共享 RAM、进程 CPU、联锁等待和任务结果。

## 查看与复现

打开 Orin-1.7.html 即可在离线浏览器切换场景、策略和轮次。Orin-1.7.csv 每行对应一轮。也可在源码目录执行以下命令，使用 Python 标准库重建报告。

```bash
python3 analyze.py
```

设备上的工作目录为 `/home/rock/EdgeHarness-NDcwgT/v1.7-lab`。已保留 1.6。可在 Ubuntu 桌面打开「EdgeHarness 预测实验台 1.7」，或在该目录运行 `bash start.sh`。右上方菜单选择 B 策略，A 固定为直接推理。点击「实验记录」查看同目录 runs 的对照数据。多组实验按两两比较拆开显示。堆叠侧夹复现实验请选择自由操作、12 条候选、102 mm、初始布局、开启视觉联锁。UI 默认 8 条候选，批量测试脚本设为 12 条。

- 「预设 A/B」使用预定动作。仅在用户首次提交自然语言指令或点击「预加载 Qwen」时启动独立规划服务。设置 EDGE_PRELOAD=1 可在启动时预加载。手动发送的首条指令可能包含模型加载，窗口的总用时包含这段等待。
- 「指令 A/B」先调用一次模型生成高层计划，再在两组中复用。常规「发送并执行」与并发监视推理走不同的执行路径。表中的 TTFT 仅对应后台 Qwen。
- 离线复测使用 Qt offscreen 与 EGL，不显示窗口。已有的 4 个旧版规划服务在测试中保留。桌面运行可能改变渲染负载和模型驻留占用。两轮间重置物理状态与前缀缓存，模型权重保持加载。

```bash
bash load/build.sh
bash run.sh verify
bash run.sh stack:bghcr stack:rchgb
bash run.sh stack:rm stack:mr dual:br
bash run.sh full:rb
QT_QPA_PLATFORM=offscreen python3 test_ui17.py
python3 analyze.py
```

源码压缩包包含测试音频、运行时代码、原始测量和复现脚本。未附权重、第三方二进制库或 TensorRT 引擎。在本机另建目录时应与 v1.4-lab、v1.1 同级。可以用以下命令复用已存在的依赖。在新设备上需自行准备等效依赖，并为对应 GPU 生成与引擎接口匹配的 vision.plan。

```bash
for item in deps frame.bin vision.plan vosk vosk-model-small-cn-0.22; do
    ln -s "../v1.4-lab/$item" "$item"
done
bash load/build.sh
bash install.sh
```

板端环境为 Ubuntu L4T R36.4.7、MAXN、CUDA 12.6、TensorRT 10.3、MuJoCo 3.3.7、PyQt5 和 Python 3.10。使用 `~/llama.cpp` 中的库与 `~/models/qwen3.5-9b-q4_k_m.gguf`。交互语音功能沿用同级 v1.1 的 Vosk 路径。原始结果使用同一份 worker，SHA-256 为 `95de9f5d2bc7adacb06cfaf6bcfc6cf56c52016bd6b983d80a2294835a02fb01`。

## 运行时策略

|标记|视觉路径|预填充与缓存|调度与 CPU|
|---|---|---|---|
|b|CPU 排列通道、显式搬运、CPU 检测归约|512 整段|各线程直接调用|
|g|映射输入、CUDA Graph、GPU Top-1|512 整段|Runtime 分通道执行|
|h|同 g|固定 32，无复用|复现 1.6 的策略|
|c|同 g|首次 416 + 96，命中后单次 96|复用前缀，无主动让行|
|r|同 g|首次 16 × 32，命中后 3 × 32|同步边界按前台需求让行，默认 4 个物理预测线程|
|m|同 r|同 r|预测线程数取候选数与 CPU 逻辑核数的较小值，本次为 12|

语言后端均为同一份 llama.cpp，统一启用两序列、共享上下文。h 表示在此环境复现旧策略。请在同轮内比较，避免将几次板端运行的绝对值直接相减。b 和 g 同时改变视觉路径和队列，g 和 h 在当前实验中仅改变预填充提交粒度。h 与 r 同时改变前缀复用和让行，无法单独估算让行收益。m 仅在侧夹搬运与瓶盖承托等物理预测任务中有额外作用。

### 实现要点

1. load/pipeline.hpp 对序列 0 的前 416 个 token 逐项匹配。在同一模型和上下文中通过 llama_memory_seq_cp 保留序列 1，用于复用混合架构的序列状态。清除旧的工作序列后恢复前缀，校验位置，异常或未命中时完整重算。每轮重置缓存身份。未把序列序列化到 CPU。两种复用策略都经过冷计算、重复输入、更新后缀、重置和改变前缀的检查，结果见 verify.log。
2. load/runtime.hpp 中各执行通道有独立线程。r 在预填充块与解码 token 之间判断有无就绪的前台请求。仅在有请求时进入条件变量等待。预填充的单次等待预算为 3 ms，解码为 1 ms。实际唤醒受系统调度影响。当前前台负载是 YOLOX。控制回调在 Qt 中运行。已经提交的 GPU 内核无法通过这个机制中断。
3. load/fast.hpp、pixels.cu 将通道整理和分类归约移入 GPU。固定输入形状为 640 × 640 × 3。对照路径回传 8400 × 85 个 float，共 2,856,000 字节。优化路径回传一个 8 字节的分数与索引。这里统计的是显式结果拷贝大小。Qt 到共享文件、读取图像与设备内存访问仍有开销。该优化只适用于当前监视任务需要的最高分类结果，不能直接代表完整检测框、分割或姿态估计的成本。
4. predict.py 中的 MuJoCo rollout 保持候选集、预测长度、打分和执行规则一致。每次预测未来 240 ms，执行约 120 ms 的选中轨迹后重新规划。控制回调仍同步等待结果。

## 与开源项目的对应关系

- [NVIDIA TensorRT-LLM](https://nvidia.github.io/TensorRT-LLM/features/kvcache.html) 支持复用多个请求的缓存。c 是基于同一 llama.cpp 后端的单槽前缀复用对照，未复刻分页管理与淘汰策略。
- [vLLM](https://docs.vllm.ai/en/latest/configuration/optimization/) 按 token 预算对预填充分块，并优先调度解码。h 只用于观察固定分块的影响。这里没有多用户连续批处理。
- [NVIDIA Isaac ROS NITROS](https://github.com/NVIDIA-ISAAC-ROS/isaac_ros_nitros) 关注硬件加速环境下的消息传输。g 在同一进程内优化图像与分类结果路径，没有运行 ROS 传输栈。

以上对照用于理解策略适用条件。板端没有运行这些项目的完整系统，不能据此比较产品性能。

## 方法与限制

- 每个视觉周期为 33 ms，语音每 4 s 处理相同录音，Qwen 每 5.5 s 读取任务状态与检测类别。后台请求将状态写入固定模板末尾，输入 512 token、输出 64 token。重复前缀比例高，第一条冷请求和后续命中请求需分开看。更换系统提示或长历史发生变化可能无法命中。
- 视觉 P99 从计划释放到结果可用，按每轮最近秩计算，汇总取每轮 P99 的算术平均。视觉按时率为 33 ms 内完成数除以已执行和已跳过的总周期。相邻视觉周期可能使用同一张图。camera_fps 按返回结果中的不同渲染帧号计数。
- Qwen 第一 token 窗口从计划释放到选择出第一个 token，包含队列等待。以视觉任务计划释放时间判定是否处在该窗口，跳过的周期也补回计划时间。此指标说明延迟与首 token 等待的重叠程度。窗口外仍可能有解码。
- 回调间隔测量主线程两次进入控制更新之间的墙钟间隔。2 ms 是仿真时间步长。画面年龄超过 160 ms 时暂停推进动作指令，保留原关节目标并继续仿真。hold_s 按仿真时间计，wall_s 为完成动作的墙钟时长。P99 不能充当最坏情况保证。
- 任务时间不计装载、预热和最后在途请求的收尾。CPU 核数为进程 CPU 时间与任务墙钟之比。tegrastats 每 200 ms 采集整机 GPU、RAM。无可用 EMC 数据，无法据此推断实际带宽或独占显存变化。
- runs 目录的 events.csv 文件中，Q 行最后一列代表复用 token 数，V 行为帧号。profile.csv 给出每个后台请求的 32-token 块数、等待、让行与缓存处理时间。原始试跑 20261218-165705-tmpy2e37xzv 因 NumPy 布尔值写入 JSON 失败，没有 summary.json，未计入统计。修复后重跑完整配对。
- 实验用 MuJoCo 的状态进行动作规划和接触判断。Qwen 监视输出不参与逐次动作决策。结果仅供验证系统调度、物理仿真与性能取舍。未验证真实触觉、防滑、实机安全或开放指令生成质量。
