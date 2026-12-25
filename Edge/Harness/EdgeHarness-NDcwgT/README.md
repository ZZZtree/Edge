# EdgeHarness · Jetson 四模型推理基准

在同一个 C++17 进程内复用模型、执行上下文和固定缓冲区，定时发出相同的推理请求，比较直接并发、分块及协作调度。所有输入离线回放。无机器人执行接口，无麦克风或摄像头采集。

## 快速开始

本次设备目录为 `/home/rock/EdgeHarness-NDcwgT`。原设备直接运行下列命令即可，新设备请先阅读依赖部分。

```bash
cd /home/rock/EdgeHarness-NDcwgT
bash run.sh
```

每次新建 run-XXXXXXXX 目录。建议从 summary.csv 查看汇总，从 trials.csv 检查各轮稳定性。requests.csv 逐请求记录计划到达、实际开始、完成、首 token 耗时和输出摘要。将 trace.json 导入 Perfetto 可查看各轮 CPU 侧的推理调用区间，时间单位微秒，各轮从零开始，非 GPU kernel 跟踪。

```bash
# 缩短试跑，依次执行直接并发和 Harness
MODES=dh ROUNDS=1 GAP=3000 CHUNK=64 bash run.sh
# 修改下面目录名以复核本次完整实验
python3 verify.py run-NlmVQ5Is/requests.csv dchchdhdc 3 3000
python3 report.py run-NlmVQ5Is/requests.csv
python3 simulate.py calibration.csv
```

## 工作负载与接口

| 文件 | 作用 |
|---|---|
| main.cpp | 模型加载、预热、单模型采样和多轮对照 |
| harness.hpp | 固定四路工作线程、周期释放、分块边界让行和请求跟踪 |
| trt.hpp | YOLOX-S 与 G1 各拥有独立 TensorRT 上下文、非阻塞 CUDA stream、常驻输入和页锁定输出 |
| language.hpp | Qwen3.5-9B Q4_K_M，llama.cpp CUDA，独立请求清空 KV 状态 |
| speech.hpp | Vosk 中文 CPU 推理，每次话语新建识别器，复用权重 |
| image.py | 预处理 640×640 BGR 图像，等比缩放，右侧及下方补 114 |
| simulate.py | 基于独立运行的 GPU 任务耗时模拟单执行槽阻塞 |
| report.py / verify.py | 时延、超时、输出一致性统计和回归检查 |

语音样本 command.pcm 为本地合成的“请找到桌子上的红色杯子”，16 kHz 单声道 S16LE。图像取自 TensorRT 自带的猫图。模型初始化时先跑一次 ASR 和目标检测，将识别文本与最高分 COCO 类别写入固定场景历史。计时阶段各路独立回放这组输入，保持语言模型负载一致。策略输入为 480 维确定性合成观测，29 维动作仅作推理输出核对。未测真机运动效果、检测精度或实时语音指令到动作的闭环。

## 实验协议

- `d` 直接并发，整段 512 token 预填充。`c` 固定 64 token 分块。`h` 相同分块，并在分块和解码步开始前检查周期任务。若 GPU 前台任务尚未完成或下一次释放不足 0.5 ms，语言线程等待并复查。已提交的 kernel 不会被强制中断。
- 三种模式使用相同线程、模型、预热、输入和显存分配。无 Harness 基线指关闭分块及协作调度，保留统一计时外壳。部分 CPU 和 GPU 工作可并行。
- 默认顺序 dch / chd / hdc。每轮 9 秒，策略每 20 ms、视觉每 33 ms，语音和语言每 3000 ms 分别偏移 60 和 100 ms，固定贪心生成 16 token。接收所有请求，迟到继续执行。每个模式共 1350 次策略、819 次视觉、9 次语言和 9 次语音推理。
- 延迟从计划释放计到完成，包含唤醒和排队。视觉已预处理，计时含推理与输出拷贝，不含图像采集、预处理、NMS。策略和视觉超时分别按 20 和 33 ms 统计。P99 为最近秩，轮次合并后计算。TTFT 计入排队，解码速率按首 token 后的 15 步计算。ASR 以整段录音一次性解码，耗时不含录制等待。
- 仿真用早期校准轨迹 calibration.csv，固定时长 12 秒。单执行槽只模拟 GPU 三类任务，前台先到先服务，后台在每个分块或 token 结束后让行。仅用于判断阻塞风险，不外推为 GPU 实测。

## 本次数据

用浏览器打开 EdgeHarness.html，在顶部选择分块长度。图中可切换策略和视觉，以及同一模式的第 1 至 3 次运行。每个点表示一次真实请求。

| 目录 | 分块 | 对照 |
|---|---:|---|
| run-NlmVQ5Is | 64 token | 三种模式各三轮 |
| run-0vKvP0Fc | 32 token | 三种模式各三轮 |

两组分别启动进程，每组有独立的直接并发基线。策略及视觉校验值只抽样求和，无法替代完整张量误差检验。保留的软件环境与哈希见 env.txt、models.sha、runtime.sha、source.sha。用 python3 dashboard.py 可从上述记录重建对照网页。复现校准仿真时使用原始 calibration.csv，生成这份历史轨迹时尚未接入 ASR，视觉输入为固定数值张量，语言输入为另一段 512 token 样例。正式两组四模型实测均使用新程序。

## 从源码部署

测试环境为 AGX Orin 64GB、Ubuntu 22.04、L4T 36.4.7、CUDA 12.6、TensorRT 10.3、MAXN。需具备 CMake、g++、Python 3、pip、NumPy、OpenCV、curl、unzip、trtexec、TensorRT 开发库、已用 CUDA 构建的 llama.cpp 以及本地 GGUF。原机 llama.cpp 未保留 git 提交号，归档给出动态库哈希。使用其他版本时需确认 llama_memory_clear、llama_get_memory 等接口兼容。

```bash
# 只在新工程目录执行。下载公开权重和 Vosk 库并本地编译 TensorRT 引擎。
bash prepare.sh
# 若没有 NVIDIA 样例图，先用 python3 image.py /path/to/photo.jpg 生成 frame.bin
LLAMA=$HOME/llama.cpp MODEL=$HOME/models/qwen3.5-9b-q4_k_m.gguf bash run.sh
```

不随源码分发模型权重或板端动态库。网络下载脚本检查 SHA-256，默认使用项目目录，不改系统安装。TensorRT 引擎需在目标环境构建。替换图像、语音或量化文件后应重新跑所有对照。

## 模型来源

- [通义千问 Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) 使用设备原有量化文件，第三方量化来源未核实。
- [旷视 YOLOX-S](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/demo/ONNXRuntime/README.md) 官方 ONNX，构建时启用 FP16。
- [宇树 G1 速度策略](https://github.com/unitreerobotics/unitree_rl_lab/tree/4960b84732b0c2ec593dccbfe963fda1bcd7b1e3/deploy/robots/g1_29dof/config/policy/velocity/v0) 官方 ONNX，TensorRT 默认精度。
- [Vosk small Chinese 0.22](https://alphacephei.com/vosk/models) 使用 ARM64 Vosk 0.3.45 的 C 接口。

当前是固定四路负载的测试框架。暂不支持任意后端热插拔、统一内存池、动态准入和硬实时保证。
