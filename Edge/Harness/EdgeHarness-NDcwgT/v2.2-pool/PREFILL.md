# Qwen Prefill 算子与分块测试

在已有的 Orin 项目中复现。使用同一份 Qwen3.5-9B Q4_K_M 和当前安装的 llama.cpp。每次指定新目录，避免覆盖历史数据。桌面和默认实验策略不变。

```bash
cd ~/EdgeHarness-NDcwgT/v2.2-pool
bash pfprobe.sh runs/pf-test profile
bash pfprobe.sh runs/pf-test lean
bash pfprobe.sh runs/pf-test bench
bash load/build_multi.sh
EMC=1 bash multi.sh runs/pf-sim EIJ IJE JEI
python3 prefill_report.py runs/pf-test runs/pf-sim
```

profile 与 lean 使用本机 Nsight Systems 跟踪热机后的单次模型调用。先执行四次同长度调用，再对第五次标注 NVTX 范围。32 与 96 为输入分块长度，1 是单步形状的对照。两组的 1 token 路径均保留输出。GPU 内核时长按名称累计，active_ms 是内核时间区间的并集。32 与 96 的输出投影对应唯一一次 gridX 为 248320 的 mul_mat_vec_q。跟踪可能干扰时延，实际收益使用另一次无跟踪的 bench 实验评估。

bench 对同一固定 512 token 文本分别按 16、32、64、96、128、512 分块，交替先后顺序，各 4 轮。每轮重置模型记忆，记录 llama_decode 及 llama_synchronize 的墙钟时间。输出 token 的选择、加载权重、清空状态、日志与分词不计入。submit_ms 中可能已有 GPU 工作与 CPU 重叠，fence_ms 包含等待 GPU 完成。二者不可解释为纯 CPU 与纯 GPU 耗时。单次分块的平均分摊成本与生成 token 的间隔是不同指标。

完整实验沿用 MULTI.md 中的 25 Hz Marvin 双臂连续搬运。每种策略 3 轮，除前缀和每条指令的输入分块配置外，其余设置相同。E 是原始前置计算。I 对 416 个公共 token 的 13 个块，以及后续每条 96 token 指令的前两个块关闭 logits，模型仍更新 KV 和循环状态。J 同样关闭公共前缀的 logits，将指令的 96 token 合为一次调用，保留最后一个输入位置的词表输出。未改动 Decode。前置计算先于请求，故不能将其节省直接加到首 token 收益上。模型选择来自首个 token 的两项候选分数，其后 31 个 token 用于负载测试，不进入控制。

本次输出位于 runs/pf0400 与 runs/pfmulti。结果包内的 SQLite 只保留 NVTX 范围、内核时刻及名称等复算字段，原始跟踪保存在 Orin 上。解压后执行 `python prefill_report.py runs/pf0400 runs/pfmulti` 可重建报告，只需 Python 3 与 NumPy。打开 runs/pf0400/Prefill.html 查看三组实测。成本表在 cost.csv，完整任务汇总在 combined.csv。

零输出批次依赖当前后端对全零 llama_batch.logits 的支持。切换引擎版本或模型后应重新验证。选择 I、J 为显式实验模式，默认不启用。
