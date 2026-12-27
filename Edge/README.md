# Edge 项目索引

本目录包含开发机快照、Orin 工程归档、按模块整理的 Orin 源码浏览副本和仿真报告。原工程未移动。浏览副本按功能整理，保留原始依赖布局的版本在 Orin/Orin.tar.gz。请勿把这些目录直接覆盖到正在运行的工作区。

| 入口 | 内容 |
|---|---|
| [Harness](Harness/) | EdgeHarness-NDcwgT 全部工程版本、v2.2-pool/v23 原生后端、rc365、推理与调度实验、edgeharness Python 接口 |
| [Brain](Brain/) | brain、brain9、desk_pose 三摄 Qt、v1/brain9.gguf 微调适配器 |
| [Motion](Motion/) | motion 执行器、MotionRuntime 各阶段实验 |
| [SDK](SDK/) | Marvin–DexHand SDK 0.6.0 源码、手册、测试、原发布 ZIP，vendor 内的两版厂商双臂 SDK |
| [DualRuntime](DualRuntime/) | Orin 双臂协作的增量源码，包含 [双臂仿真](DualRuntime/dualloop/DUAL.md)、[圆柱交接](DualRuntime/dualloop/HANDOFF.md)、视觉脚本、实验和测试。依赖已配置的 portable 环境。 |
| [Runtime](Runtime/) | portable 顶层脚本、dualloop、robot_bus、robots、桌面入口、推理动态库等 |
| [PC](PC/) | 本机 portable、kitchen、MotionRuntime 源码、资产、训练及实验数据。模型原始权重位于 PC/portable/base，9B 微调产物位于 PC/portable/brain9 |
| [最新仿真结果](PC/portable/dualloop/TestReport.md) | 大小脑协同与技能消融，含 Orin、PC 原始数据及复核脚本 |
| [Docs](Docs/) | 交接文档、历史技术报告、Linux 链接清单和 PC 文件哈希 |

## Orin 恢复

- Orin/Orin.tar.gz 保留板端 portable、EdgeHarness-NDcwgT、MotionRuntime、marvin-dexhand-sdk、厂商 SDK、llama.cpp/build/bin、BGE 和桌面启动文件的原路径结构。Windows 浏览副本未展开 Linux 链接，链接映射见 Docs/Linux-links.tsv。
- 另有一个同名目录在板端 /home/rock/Edge。要携带板端量化推理环境，请一并复制该目录内的 models/qwen3.5-9b-q4_k_m.gguf。它是与原模型共享数据的硬链接，请勿原地修改。电脑端的训练权重和 LoRA 适配器不能直接代替该文件。Orin/SHA256SUMS 中的第二行用于核对这份板端权重。
- 在 Linux 上将压缩包和 models 放入同一个目录，执行 sha256sum -c SHA256SUMS。使用 tar -xzf Orin.tar.gz -C 目标空目录 解压，再将 models 内的 GGUF 放入解压后的 models 目录。脚本中存在原主目录和 /home/rock 绝对路径，迁移到其他位置需要调整。板端工程仍使用原安装的 JetPack、CUDA、Python 环境。本包未包含操作系统、Git 元数据、临时缓存、历史第二工作树及整个外部依赖环境。
- 仅做仿真时，在已配置好路径和环境的板端运行 cd ~/portable 后执行 bash dualloop/run.sh replay。SDK 是真机控制代码，使用前阅读 SDK/marvin-dexhand-sdk/AGENTS.md 和安全说明。本次备份未启动硬件。
- 电脑端校验可在 Edge 目录执行 python Docs/verify.py。清单不包含清单自身。仅用于本人备份，含模型、实验数据和厂商资料。
