# EdgeHarness ｜ 资源评测补充

在原有工程下新增 profiling 目录。独立运行 edge_profile，保留原版 edge_bench 与旧对照数据。measured/resources.html 提供交互看板。measured/resource_metrics.csv 与 JSON 汇总 CPU、GPU、内存与功率，逐点数据保存在 sensors.csv、cuda.csv、nvmap.csv。

## 评判顺序

1. **先核对工作量和结果。** 保持输入、请求时间、生成长度和模型一致。报告提交、完成、拒绝、取消、超时与结果差异。跨分块的输出存在差异时，不宣称质量相同。
2. **优先保障前景任务。** 分别报告 G1 的 20 ms 和视觉的 33 ms 截止违约率、P99、最大值。若目标为本轮零超时，只有 c 符合。短测不能证明硬实时。
3. **检查资源余量。** 记录进程 CPU 核数与最忙核心、系统 GPU 活跃时间及频率、EMC 压力、进程内存、设备分配、可用内存低水位和交换空间。长期运行还要看是否持续增长。不能以某个瞬间的利用率直接判断吞吐或瓶颈。
4. **比较服务质量与代价。** 在满足实时要求的配置中，再比较首 token、解码速度、语音耗时、每组能耗。根据后续要部署的模型设定余量预算，无通用的 GPU 目标百分比。

## 板端复测

Jetson AGX Orin 64 GB，12 个在线逻辑核。原版 5 种配置各 2 轮，每轮 9 秒，顺序 bcfkttkfcb。90 秒计划窗口，7,290 次请求全部完成。每种模式有 900 次运动、546 次视觉、6 次转写、6 次语言请求。下表所有数字均来自本次启用采样器的回放。进程 CPU 为平均等效核数，GPU 为整机平均活跃率，RSS 和 NvMap 为进程采样峰值。时延单位为 ms。

|模式|进程 CPU|系统 CPU|GPU|RSS GiB|NvMap GiB|运动 P99|视觉 P99|超时次数|平均首 token|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|b 直接整段|0.83|9.42%|60.55%|7.33|6.26|48.55|408.57|206|769.77|
|c 直接分块|0.78|8.21%|73.29%|7.30|6.26|5.25|23.11|0|1424.26|
|f 队列分块|0.80|8.42%|74.42%|7.26|6.26|5.76|22.38|1|1417.69|
|k 加前缀缓存|0.80|8.55%|60.39%|7.26|6.26|5.67|29.54|3|785.36|
|t 缓存加计算图|0.70|8.36%|60.46%|7.26|6.26|4.97|23.27|2|794.31|

- f 和 t 的 GPU 平均活跃率相差 13.96 个百分点，首 token 平均耗时相差 623 ms。t 有 4/6 次前缀命中，重复计算量较小，视觉超时却多了 1 次。两种模式的三路平均功率分别约为 36.17 W、28.32 W。
- 所有模式的 GPU 活跃率 P95 都为 99%，最忙核心利用率 P95 均为 100%。系统平均 CPU 低仍可能存在单核压力。没有通过这些采样确定某个算子是瓶颈。
- 同一进程常驻四个模型，预先创建缓存后备区和计算图，再按模式切换执行路径。五组 NvMap 峰值一致，无法从本实验推断单独部署时的内存节省。整机 RAM 峰值 14.19 GiB，CUDA 可用量最低约 46.93 GiB，Swap 使用量采样均为零。
- c、f、k、t 的固定 32 分块输出一致。b 有 2/6 条生成序列与 f 不同。以固定输入离线回放测量，未做语义评估。两轮不足以证明细小差异可重复。

## 计量口径

- 读取 /proc/stat、/proc/PID/stat、/proc/PID/status 及 /proc/meminfo。进程 CPU 等效核数为进程用户态和内核态 CPU 时间增量除以实际经过时间。1 核约占这台设备总 CPU 时间的 1/12。系统 CPU 将空闲和 I/O 等待计为空闲。进程 RSS 包含驻留映射与共享页面。
- [NVIDIA tegrastats](https://docs.nvidia.com/jetson/archives/r36.4.4/DeveloperGuide/AT/JetsonLinuxDevelopmentTools/TegrastatsUtility.html) 设定间隔 100 ms，实际约 117 ms。GR3D 表示 GPU 活跃时间占比，无法按进程拆分。EMC 为当前工作频率下的相对负载。功率为三路遥测读数之和。按实际采样间隔加权，丢弃跨轮的差分窗口，因此与原始 analysis.py 等权均值略有差异。P95 为样本最近秩。
- [CUDA for Tegra](https://docs.nvidia.com/cuda/cuda-for-tegra-appnote/index.html) 说明集成 GPU 与 CPU 共享物理内存。约每 0.5 秒读取一次 nvmap/iovmm/clients，筛选基准进程 PID。这个值可观察驱动分配，不代表独占物理显存。进程内每 250 ms 调用 cudaMemGetInfo 查询剩余空间，实际能分配的大小还受其他客户端和系统换页影响。**不可把 RSS、NvMap、系统 RAM 相加。**
- 以单调时钟和 ledger.csv 对齐，加载与预热合并为独立窗口。每模式有 152 至 154 个 CPU/GPU 样本、72 个 CUDA 样本和 35 个 NvMap 样本。查询线程和采样进程均有开销，采样峰值可能低于真实瞬时峰值。没有单独量化监控开销。

## 复现

在原工程根目录运行，模型与编译依赖见上级 README。使用新目录名，避免覆盖结果。

```bash
cmake -S profiling -B profiling/build -DCMAKE_BUILD_TYPE=Release
cmake --build profiling/build -j2
# 可选，仅为只读 tegrastats 和 NvMap 提供权限
sudo -v
bash profiling/run_profile.sh repeat01 bcfkttkfcb 3
python3 profiling/check.py profiling/repeat01
node profiling/test_report.cjs profiling/repeat01/resources.html
```

未授权时可采集普通用户可读的指标，缺失值显示为破折号。check.py 是本次五模式、完整权限与 12 核的归档验收脚本。自定义模式下使用 python3 profiling/report.py profiling/目录名 生成看板。
