# EdgeHarness 1.0

面向 Jetson 的多模型推理运行时。重点是并发时如何保护周期任务，同时量化语言、语音、内存和功率的代价。打开 EdgeHarness-1.0.html 查看交互实测，RESULTS.md 给出方法和结论。

## 在现有 Orin 上运行

```bash
cd /home/rock/EdgeHarness-NDcwgT/v1.0
bash demo.sh
MODES=bcfkt bash demo.sh
```

默认使用 f 固定 32 分块，每次创建新目录。demo.txt 来自一次预热的语音、视觉和 Qwen 组合推理。后续计时按同一到达计划回放四个模型。通过环境变量 MODEL、MODES、ROUNDS、GAP、CACHE_MIB、BUDGET_MIB 控制实验。可先执行 sudo -v 让系统自带的 tegrastats 读取 EMC，未授权时脚本尝试普通权限采样，缺失指标记为 -1。模型与采样解析器以普通用户运行。

## 模块与执行路径

```text
离线计划 ──┬── b / c ── 4 条直接调用线程
           └── Runtime ── 模型注册、预算准入、每条执行通道独立排队
                ├── motor     G1 TensorRT       20 ms
                ├── camera    YOLOX-S TensorRT  33 ms
                ├── voice     中文 Vosk          3 s
                └── language  Qwen3.5-9B        3 s
                    ├── 384 token 前缀状态存取
                    └── prefill 分块 → 16 token 贪心生成
请求时间戳、预算账本、tegrastats → analysis.py → metrics.json / trace.json
```

- runtime.hpp 与 example.cpp 提供 C++17 注册、异步提交、取消、过期、退出和资源统计。FIFO、固定优先级、EDF 在同一通道内选任务。实测每个模型各有独立通道，无法由此证明 EDF 优于 FIFO。预算为模型声明值，不能限制 CUDA 驱动实际分配。
- pipeline.hpp 与 controller.hpp 实现反馈控制。G1 服务时间达到 6 ms、视觉达到 18 ms、EMC 达到 25% 或三路功率合计达到 24 W 时选 32，连续两次低压力后恢复 64。功率达到 24 W 或结温达到 78 ℃ 时额外等待 2 ms。传感器读数超过 1 秒失效。让行按前景请求判断，每次最多 8 ms。参数是本机试验值。
- arena.hpp 管理对齐、最佳适配、空闲区合并与共享租约。4 MiB 锁页池存放 TensorRT 输出。另一个主机池保存 llama.cpp 序列状态，按完整前缀 token 查找，跳过仍被借用的条目进行 LRU 淘汰。容量不足时退回重算。缓存限定单模型、单上下文、单语言线程，跨会话使用前要隔离身份。后端自身的工作区和设备 KV 仍由后端分配。
- trt.hpp 对静态输入地址捕获 enqueueV3 和异步回传，每路单独 stream，完成同步后使用输出。private_backend.py 在独立目录编译 llama.cpp 的变体，跳过无需采样的中间预填充块的 logits 回传。仍计算输出层，最后一块和生成阶段照常取 logits。补丁见 prefill.patch。

## 从源码构建

PC 上可独立运行核心与仿真。仿真按历史 Orin 单模型记录 calibration.csv 校准一个不可抢占的 GPU 执行槽，只含运动、视觉和语言，不能直接预测多流实机结果。每种配置重复两次校验确定性，输出表格和时间线。

```bash
cmake -S . -B cpu-build -DEDGE_JETSON=OFF
cmake --build cpu-build
ctest --test-dir cpu-build --output-on-failure
python simulate.py
python simulate.py --gap 1000 --burst 3 --capacity 8 --out overload
g++ -std=c++17 -O2 -pthread pool_bench.cpp -o pool
```

实机依赖 Jetson Linux R36.4.7、CUDA 12.6、TensorRT 10.3、CMake、g++、Python 3、OpenCV、NumPy、curl、unzip。需要已编译 CUDA 共享库的 ~/llama.cpp 和 ~/models/qwen3.5-9b-q4_k_m.gguf。版本指纹见 backend.sha、models.sha。设备上的 llama.cpp 没有 Git 元数据，无法保证任意上游版本兼容。prepare.sh 下载并校验 ONNX、Vosk，使用板端 trtexec 构建引擎。默认图片来自板载 TensorRT 样例。

```bash
bash prepare.sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j3
ctest --test-dir build --output-on-failure
bash demo.sh
# 仅 l 和 x 需要兼容的 llama.cpp CMake Makefiles 与对象文件
python3 private_backend.py
```

## 复现实验

下列目录名须未被占用。源码包已经包含同名的实测结果，请在新副本中保留旧数据并将其移至其他目录，或为新一轮选择新目录名。audit.sh 和 dashboard.py 读取下方三个固定名称。

```bash
M="$HOME/models/qwen3.5-9b-q4_k_m.gguf"
bash run.sh "$M" compare bcfkttkfcb 3 3000 256 8192
PREFIXES=2 bash run.sh "$M" pressure fk 4 3000 64 8192
bash run.sh "$M" ablation dfaglkxxklgafd 3 3000 256 8192
bash audit.sh "$M"
python3 dashboard.py
node test_dashboard.cjs
```

修改输入可执行 `python3 image.py other.jpg`，替换 command.pcm 为 16 kHz 单声道有符号小端 16 位原始音频，或设置 OBSERVATION 指向 480 个有限 FP32 值的二进制文件。默认 G1 输入为固定正弦向量。程序没有发送运动命令的接口。视觉使用最高分 COCO 类别，未做完整检测后处理。计时不含图像预处理、音频采集、启动、预热或物理仿真。
