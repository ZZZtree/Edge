# EdgeHarness V0.2 · 四模型异步推理 Runtime

本版把请求控制逻辑抽成仅依赖 C++17 标准库的 `runtime.hpp`。Jetson 实验程序在这个核心上注册 Qwen3.5-9B、YOLOX-S、宇树 G1 与中文 Vosk。框架只运行离线推理，没有机器人执行接口。结果见 RESULTS.md 与 EdgeHarness-v02.html。

## 1. 不依赖 GPU 的使用方法

```bash
g++ -std=c++17 -O2 -pthread example.cpp -o example
./example
cmake -S . -B build-core -DEDGE_JETSON=OFF
cmake --build build-core -j2
ctest --test-dir build-core --output-on-failure
```

`example.cpp` 是最小注册示例，用一个确定性的向量函数演示提交和取消。真实模型可捕获已加载的上下文，参见 queued.hpp。每个回调接收 std::any，返回结果经 future 交给调用方。传递大张量时建议用持有所有权的 shared_ptr，勿传递可能悬空的临时地址。

```cpp
edge::Runtime rt(256ull << 20, 32, edge::Order::EDF);
rt.register_model({"vision", "camera", 192ull<<20, 4ull<<20, 2, true},
                  [&vision](const std::any&) { return vision.run(); });
rt.start();
auto now = edge::Clock::now();
auto req = rt.submit_async("vision", {}, {now, now+std::chrono::milliseconds(33)});
auto result = req.result.get();
rt.stop();
```

### 生命周期与并发约定

- 单一管理线程负责注册、启动、停止，启动后可由多个生产者并发提交、取消和查询快照。当前不可热插拔。停止时取消尚未开始的工作，并等待执行中的任务返回。
- Spec 参数依次是模型名、执行通道、常驻字节预算、每请求临时字节预算、优先级和是否为前台。每个通道一个工作线程，同通道串行，不同通道可重叠。支持 FIFO、固定优先级和 EDF，平局按入队 ID 排序。四路实测各有独立通道，跨通道协调依赖分块处让行。EDF 的同通道排序另由核心测试验证。
- Options 中 release 控制最早开始时间，deadline 是软截止时间，逾期仍交付并计数，expires 是结果有效期。排队中的过期请求由计时线程收回。执行中的取消或过期不会终止 GPU kernel，回调完成后再丢弃结果并归还临时预算。future.wait_for 只限制调用方等待。
- 用户回调需要在返回或抛错前完成设备访问，不可等待同一通道上尚未执行的任务。普通 C++ 异常转为 Failed。现有厂商示例适配器中的致命初始化或 GPU 错误仍可能令基准进程退出。
- 容量按排队加执行中的请求总数计算。接收请求时即保留临时额度，结束后归还。常驻额度按模型声明记账，队列容量和额度不足时返回 Rejected。这不是物理显存上限。模型由应用提前加载，预算无法拦截厂商内部内存分配。

## 2. 在 Jetson 上运行

原机使用独立目录，复用上级 V0.1 中的 TensorRT 引擎、图像缓存、Vosk 库及权重。保留上级目录及其软链接。

```bash
cd /home/rock/EdgeHarness-NDcwgT/v0.2
bash run.sh
# 快速跑直接并发、完整调度各一轮
MODES=dh ROUNDS=1 GAP=3000 CHUNK=32 bash run.sh
```

新机器需使用 ARM64 Linux、CMake、CUDA、TensorRT 开发包与 trtexec、Python 3、NumPy、OpenCV、curl、pip、unzip，并另备兼容的 llama.cpp CUDA 构建和 Qwen3.5-9B Q4_K_M GGUF。板端版本为 L4T 36.4.7、CUDA 12.6、TensorRT 10.3、GCC 11.4，llama.cpp 原始提交未知。目标机器先 `bash prepare.sh` 下载并核对其他权重、构建本地引擎。默认样例图为 TensorRT 自带猫图，也可执行 `python3 image.py /path/to/photo.jpg`。使用 `LLAMA=/path/to/llama.cpp MODEL=/path/to/model.gguf bash run.sh` 指定模型。源码包不含设备权重及底层依赖。

## 3. 实验设计

| 模式 | 执行方式 | Qwen 输入 |
|---|---|---|
| d / direct | 四路直接并发 | 512 token 一次提交 |
| c / chunk | 直接并发，按块提交 | 32 token 一块 |
| q / queued | 统一队列，关闭让行 | 32 token 一块 |
| h / harness | 统一队列，启用让行 | 32 token 一块 |

队列模式的生产者提前 4 ms 入队，工作线程等到计划释放时间。完整模式在每个分块及后续解码步之前查询前台任务，若已有任务或距下一次释放不足 0.5 ms，则通过条件变量等待，每个边界最多等 8 ms。没有 GPU 硬抢占。

默认顺序 dcqh / chdq / qdhc / hqcd，四种模式各占据每个组内位置一次。每轮 6 秒，G1 周期 20 ms、YOLOX-S 周期 33 ms、语言和语音周期 3 秒。每轮 300 次 G1、182 次视觉、2 次 ASR 和 2 次 LLM。超时从计划释放时间算到完成，P99 用最近秩。每个模式先合并四轮请求再统计。TTFT 包含排队时间，解码速度按首 token 后的 15 个输出 token 计算。未把 207 条独立采样写入混合统计。

固定输入保证四种模式可比。用合成中文音频“请找到桌子上的红色杯子”、一张猫图和 480 维合成关节观测。预热时把 ASR 转写和视觉最高分 COCO 类别写入固定场景历史，各轮独立回放，生成 16 个 token。视觉含输出拷贝，不含图像预处理与 NMS。运动与视觉校验值为抽样求和，只能粗查异常。没有测试真实动作、识别准确率或端到端闭环。

默认预算为 8192 MiB，在途上限 64。可设置 BUDGET_MIB、CAPACITY、CHUNK、GAP、ROUNDS 和 MODES。预算按 MiB 计算，G1、视觉、ASR、LLM 常驻分别记 16、192、256、7168，每请求临时保留 1、4、32、128。故意压低预算或队列容量进行负载测试时，若有拒绝，本轮会返回非零退出码并保留账本，避免把丢弃请求计为加速。

## 4. 复核

```bash
python3 audit.py run-7vGIaH0k
python3 report.py run-7vGIaH0k/requests.csv
python3 dashboard.py
```

- audit.py 和 verify.py 核对模式顺序、到达序列、请求数量、生成长度、超时统计和预算。请使用正常 Python 模式，避免 -O 跳过断言。
- 每次运行产生独立目录。summary.csv 汇总，trials.csv 按轮拆分，requests.csv 为原始请求，trace.json 可导入 Perfetto 查看主机侧调用时间线。
- requests.csv.runtime.csv 仅记录 q、h 两种进入 Runtime 的模式。各行的 peak_accounted_bytes 和 high_water 为进程截至该轮的累计峰值，其他计数为当轮增量。dashboard.py 专用于随包 16 轮固定配置，任意配置请看 report.py 的汇总。
- 模型来自本机 Qwen GGUF、[旷视 YOLOX](https://github.com/Megvii-BaseDetection/YOLOX)、[宇树 G1 官方策略](https://github.com/unitreerobotics/unitree_rl_lab/tree/4960b84732b0c2ec593dccbfe963fda1bcd7b1e3/deploy/robots/g1_29dof/config/policy/velocity/v0) 和 [Vosk small Chinese 0.22](https://alphacephei.com/vosk/models)。本次实测模型使用 V0.1 相同资产。
