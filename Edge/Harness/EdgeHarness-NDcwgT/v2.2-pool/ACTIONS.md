# 动作决策完成后的资源释放与候选输出层

本实验扩展 2.2 的独立 Marvin 实验入口。桌面默认行为和设备安装的 llama.cpp 动态库保持不变。上层优化可以单独使用原始后端。候选输出层只适用于测试中的 Qwen3.5-9B Q4_K_M、无 LoRA、二选一和固定的分块形状，不用于任意文本请求。

## 复现

在 Orin 上进入已配置依赖的工程。构建脚本从本机 ~/llama.cpp 读取源文件及匹配的 CMake Unix Makefiles 构建产物，生成修改过的两个编译单元并链接到工程下的 runs/action_head。源码片段或构建格式不匹配时应停止并重新适配。编译时不覆盖原目录。请对每次复测使用新的输出目录。

```bash
cd ~/EdgeHarness-NDcwgT/v2.2-pool
python3 load/build_action_head.py
bash load/build_multi.sh
ACTION_HEAD=1 EMC=1 bash multi.sh runs/act-repeat SIUP UPIS ISPU PUSI
bash head_probe.sh runs/pair-repeat
python3 action_report.py runs/act-repeat runs/pair-repeat
```

ACTION_HEAD=1 只为本次 C++ 推理子进程设置动态库目录。EMC=1 只为限时 tegrastats 请求 sudo。单独用原始引擎对比上层开关时可以运行 `bash multi.sh runs/upper IU UI` 和 `python3 multi_report.py runs/upper`。普通应用不应加载这个实验动态库。探针使用 Nsight Systems 及 CUDA Profiler API，计时与分析跟踪分两次进程完成。

## 对照

- I 沿用先前跳过中间 logits 的版本。保留全部 32 个输出 token。只比较 A、B 时，四组都直接读取两个候选分数，不再对整个词表执行无用的 CPU argmax。
- U 使用 I 的完整词表输出层，在候选决策回调成功后立即返回结果。任务必须声明完整的候选决策接口。普通文本生成与前缀预计算不能使用此提前返回。
- P 继续生成 32 个 token，只在选出首个动作时使用候选输出层。I 与 P、U 与 S 的工作量分别对应，可用于单独判断底层收益。
- S 同时启用候选输出层和动作决策后结束。

各组公共前缀和新指令均按 32 分块，公共前缀 416 个 token，三条新输入各 96 个 token。每轮清空前缀并执行 300 次实时画面推理、3 次固定音频识别、3 次动作选择和 2400 个控制步。具体场景与验收沿用 MULTI.md 和 LOOP.md。调度切换只发生在所有任务完成后的轮次边界，首批为不输出词表的公共前缀。图分派计数在每轮结束检查。没有对进行中的 GPU kernel 执行抢占，也没有在模拟之外发送控制指令。

## 底层实现及范围

测试后端在 32 token 输入且只有一个输出位置时，取词表权重矩阵中相邻的第 32 和 33 行，以 GGML 视图计算两项分数。两项 ID 在运行时与分词器确认。只回传两个浮点值，CPU 容器里其他候选设为负无穷。该过程保留已有量化权重和主干网络，未压缩驻留权重或释放整个 KV 上下文。普通的单 token 文本生成仍计算全词表。切换开关要求单一上下文、单语言执行队列、没有并发图复用。实验扩展不提供进程内多模型共享的通用开关。

探针在单独的进程中比较 24 对输入，每对使用相同指令，前 32 token 仅更新模型状态，计时只覆盖最后 32 token 的完整同步计算。比较 A、B 浮点分数并核对候选掩码。Nsight 另外跟踪两对计算以验证投影内核和启动网格。整机 GPU、EMC 和电源轨取仿真计时窗口样本，不能推出绝对带宽或单个模型能耗。

离线报告使用 Python 3 和 NumPy。在结果包解压目录执行 `python action_report.py runs/act1131 runs/abprobe`，打开 runs/act1131/Actions.html。数据包仅导出 Nsight 复算所需的 SQLite 字段。完整跟踪留在 Orin。
