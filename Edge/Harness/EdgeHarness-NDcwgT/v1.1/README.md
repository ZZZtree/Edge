# EdgeHarness 1.1　Jetson AGX Orin 四模型闭环

## 离线查看

解压后用浏览器打开 closed_loop/ab11/replay.html。数据包含 36 轮正式实验和独立的 6 轮 Nsight 诊断，未把两组混算。结果解读见 REPORT.md。

仅用 Python 3 标准库即可根据原始事件、物理轨迹和采样重算统计。请在工程根目录运行。此命令会重新生成结果表和回放页。

```bash
python3 closed_loop/analyze.py closed_loop/ab11 closed_loop/probe11
```

- summary.csv 汇总同一模式各轮，P99 合并事件后计算。scores.csv 按轮保留停车、视觉年龄、动作年龄、功率和内存结果。
- stages.csv 从线程唤醒、OpenCV 渲染与 CPU 排布、上传、运行时返回、后处理到发布拆分视觉耗时。runtime_ms 包含队列等待、GPU 上的工作和结果回传。显式字节数按代码路径及形状核算。
- phases.csv 以每轮语言任务开始、开始加内部 TTFT、任务结束估算 prefill、decode、其余时间。内部 TTFT 不含提交前提示词构建和排队，边界有偏差。任务按计划释放时刻归组。传感器按采样时刻归组。此处的资源负载含所有并发任务。
- guard.csv 中一次请求最多 31 个检查点。同一条 EMC 采样可能被读取多次。wait 是检查与让行的总时间。
- probe11/nsys_phases.csv 与 nsys_summary.csv 来自独立的 1 kHz 全设备 GPU 采样。gpu.caIG/live.nsys-rep 是原始记录。用下列命令可重新生成这两张表。

```bash
nsys export --type sqlite --ts-normalize=true --output live.sqlite gpu.caIG/live.nsys-rep
python3 closed_loop/nsys_phases.py closed_loop/probe11 live.sqlite
python3 closed_loop/analyze.py closed_loop/probe11
```

## 在已准备好的 Orin 上重跑

当前板端 v1.1 复用 v1.0 的模型、MuJoCo 资源及局部 llama.cpp 后端，需保留 v1.0。请使用全新输出名。仅遥测可能需要 sudo 授权，模型和仿真以普通用户运行。若未获得权限，部分遥测会缺失，此时不应拿 w 评估带宽反馈。

```bash
cd /home/rock/EdgeHarness-NDcwgT/v1.1
cmake -S closed_loop -B closed_loop/build -DCMAKE_BUILD_TYPE=Release
cmake --build closed_loop/build -j3
cmake --build closed_loop/build --target runtime_tests arena_tests example pixels_test -j2
(cd closed_loop/build/original && ctest --output-on-failure)
closed_loop/build/pixels_test
sudo -v
bash closed_loop/run.sh repeat01 bfwmphfmbhwpmhfpbwhpmwfbpwhbmfwbpfhm 6
python3 closed_loop/analyze.py closed_loop/repeat01
sudo -k
```

## 新设备准备

源码包不含模型、引擎、MuJoCo 网格、llama.cpp 源码和编译产物。环境参照 env.txt，需有 Jetson CUDA 12.6、TensorRT 10.3 / trtexec、SM 87、CMake、OpenCV 开发库、TensorRT 示例图、Python 3.10、PyYAML、numpy、cv2、curl、unzip，以及已编译的 ~/llama.cpp 和本地 ~/models/qwen3.5-9b-q4_k_m.gguf。模型与后端指纹见 models.sha 和 backend.sha。原板 llama.cpp 没有 Git 元数据。扩展依赖匹配的 llama-context.cpp、Unix Makefiles 构建布局与 ABI。

在解压后的独立新目录中运行以下命令。原板已经准备好资源，勿在复用资源的软链接上重建。缺少私有后端时可仅测 b、f、m、h。

```bash
bash prepare.sh
python3 private_backend.py
bash closed_loop/prepare.sh
```

## 阅读代码

1. closed_loop/loop.cpp 负责传感器生成、时钟、4 条异步任务通道、动作反馈及正确性预检。closed_loop/robot.hpp 负责 G1 状态、观测历史和关节动作。
2. closed_loop/fast.hpp 和 pixels.cu 完成映射缓冲、BGR 到 CHW、YOLOX-S 推理、Top-1 归约与图捕获。单帧在途，等待流完成后才重用缓冲区。只适用于当前固定尺寸及类别和置信度接口，需要框、NMS 或跟踪时需另行定义返回格式。
3. pipeline.hpp 控制特性开关、Qwen 分块和让行。runtime.hpp 提供异步提交及前台作业检查。w 在每个预填充块前检查前台作业，常规等待上限 2 ms，EMC 达到 25% 后提高到 4 ms，降至 20% 或采样失效时退出高压状态。解码只在高压时让行。上限是条件变量请求的等待时间，操作系统唤醒可能更晚。该策略不能抢占已提交的 GPU 内核。
4. private_backend.py 只跳过中间 logits 的主机回传，保留最后一块与解码。控制策略保持不变。离线语音先由 Vosk 与 Qwen 确定类别，运行中的语音重复识别和语言进度生成用于产生并发负载。停车使用视觉分类和仿真几何测距。该试验未向真实机器人发送动作。
