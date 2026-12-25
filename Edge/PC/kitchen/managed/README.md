# EdgeHarness 多模型资源管理版

运行入口是 Orin 桌面的 EdgeHarness · Marvin 多模型资源管理。原 Runtime 对照实验不变。代码在 EdgeHarness-NDcwgT/v2.2-pool/rc365，managed_ui.py 使用 managed.py 和 libeh_managed.so，沿用原工程的 C++ Runtime、逻辑资源许可、分块调度和模型。Qwen 使用仿真提供的结构化状态，YOLOX 实际推理，但类别不参与规划。

## 管理边界

- Qwen 分词的 4 KiB 临时区和 YOLOX 主机输出由同一个 4 MiB 锁页 Arena 租借。分词结束归还，视觉张量在模型卸载时归还。8 MiB CUDA 池管理 TensorRT 输入输出，支持保留以便重载或直接释放。未替换 llama.cpp、TensorRT 内部的全部显存分配器。
- 两个模拟视角共享 8 MiB CUDA 映射主机池，每路三个 800×540 RGB 槽。写入不覆盖最新帧或在读槽，满时丢弃新帧。每个槽有自己的 CUDA Graph。读者只在 read 上下文内持有图像。MuJoCo 直接 render(out=...)，去掉原 render 后的数组复制和 CUDA 入口 memcpy。保留渲染读回、翻转、GPU 预处理和 Qt 展示副本。
- sensors/history.hpp 在每个物理子步采样仿真时间、接触数、第一项关节位置、速度、加速度及控制量，使用主机单调时间戳和 2048 项环形窗口。旧数据过期，最长匹配偏差 50 ms。1 ms 为模拟时间步长，不等于墙钟千赫兹传感器。没有真实 IMU。
- 管理器每秒采样 cudaMemGetInfo 和系统可用内存。Orin 共享物理内存，取二者较小值再扣 1536 MiB 保留空间。模型准入时再次读取。Qwen 和 YOLOX 冷加载门槛分别 8192 和 512 MiB，已加载后门槛分别 192 和 32 MiB。这些为可调策略估值，不是后端硬配额。
- 余量低于 2048 MiB 时进入低水位，回升至 3072 MiB 才恢复。空闲边界缩减上下文 1024 → 512、序列数 2 → 1、前缀复用上限 128 → 0。调整会重建 llama 上下文，有停顿，模型权重仍驻留。低水位预留 120 个输出 token 后，输入最多 392 个。超长请求会被拒绝。
- 首次请求按需加载，默认 120 秒空闲卸载。余量低于 256 MiB 时回收空闲模型。准入不足时先尝试逐出另一空闲模型，仍不足拒绝推理。运行中的租约不能卸载。拒绝新推理不会禁用原生 MuJoCo 控制。
- 监控只管理此进程，旧 HTTP 服务与其他 Qt 进程不受它卸载。首次加载和恢复有延迟。压力测试提高策略保留量，未制造系统 OOM，也不证明外部突发分配时一定能避免 OOM。

## 复现

将包中源码放到原工程 rc365，在 v2.2-pool 下运行。需要原工程的传感器与运行时头文件、模型、CUDA、TensorRT、MuJoCo 和场景资源。

    bash rc365/build_managed.sh
    bash v23/env.sh rc365/managed_test.py
    bash v23/env.sh rc365/managed_ui.py --verify
    bash v23/env.sh rc365/managed_ui.py

managed_v2.log 记录双摄、缓冲饱和、并发、KV 缩扩、卸载重载和压力注入测试。managed_ui_test.log 记录 Qt 实际运行。由 make_managed.py 生成适配头，直接修改生成文件会被下一次构建覆盖。

## 本轮实测

双视角各处理 69 帧。三角形堆叠到圆形通过复核，稳定采样 92/100。累计传感器 14860 次，3111 次资源许可全部归还。控制调用 P99 为 11.83 ms。独立压力测试中 430 次已接纳任务完成，13 次超过软截止，另有 1 次新推理在调度前拒绝。低水位下 CUDA 日志显示 KV 32 → 16 MiB，循环状态 100.5 → 50.25 MiB。无同负载新旧性能对照，不能据此推算整机提速。
