# 性能测试使用说明

在 Orin 上进入 `~/EdgeHarness-NDcwgT/v2.2-pool`。原始 cleanup.sh、模型和 runs/multi 保持不变。以下命令仅执行固定场景仿真，使用同一个模型、分辨率和控制周期。串行运行，避免多个实例争抢 GPU。

```bash
bash perf/bench.sh base
bash perf/bench.sh base_touch
bash perf/bench.sh lean
bash perf/bench.sh fixed
bash perf/bench.sh cache
bash perf/bench.sh split
bash perf/bench.sh contact
```

每次自动创建带时间戳的目录，关联同名 log 和 jsonl。已编译的程序留在设备上。重新编译可在工程根目录执行 `bash perf/rebuild.sh`，依赖当前工程的 load 头文件、runs/multi.o、CUDA、TensorRT、Vosk 和已配置的 llama.cpp。不要并行编译和测试。

## 数据与复算

```bash
python3 perf/metrics.py
python3 perf/threads.py
python3 perf/report.py
```

- metrics.csv 包含各阶段 mean、P50、P95、P99、max。230-G 是拉抽屉，231-G 是第一件搬运。gate_slack 是语言首个候选返回到预定检查点之间的余量。控制间隔和相对计划时刻滞后应分别看。
- threads.csv 标注线程 TID、主线程或其他线程、累计 CPU 时间、平均和峰值单核百分比。时钟粒度为 10 ms，约 250 ms 采样，单窗口百分比可能略高于 100%。
- PROFILE.md 为对照表。短样本的决策均值仅作方向性参考。冷启动、模型加载与预热不在动作统计中。语音是并行固定录音识别，不能与动作决策耗时直接相加。
- 视觉 due 到 captured 包含仿真 tick 和排程延迟。captured 到 ready 包含渲染、前向更新及帧槽等待。ready 到 start 包含通信和队列。start 到 end 是服务墙钟时间，未分解为纯 GPU 内核时间。
- 额外帧拷贝优化只用于无显示的 CLI。图像写入共享槽后仍等待后端确认。保留窗口界面的显示副本。
- 试验中单次 96 token 后缀与现有动作输出头不兼容，batch、contact1 均触发 wrong graph for action head，被排除。split 保留最后 32 token 的输出层校验。首次监测尝试 base 因系统不提供 /proc 的 children 文件而未计入，后续使用 psutil。
- 不运行实验过程中的临时 go、more、fast、split、ctrl 脚本。复测统一使用 bench.sh，避免写入旧目录。
