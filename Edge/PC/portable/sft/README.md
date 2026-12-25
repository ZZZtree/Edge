# Qwen3.5-2B 意图 LoRA 对照
此目录是 portable 的增量实验，未接入真机。模型输出被限制为停、观、提、搬、拒五个单字，优化目标是五选一交叉熵。没有训练图像编码器、自由文本动作序列或轨迹。LoRA 位于文本模型第24层 MLP down_proj，rank 16，缩放2，冻结其他参数。缓存最后位置输入和残差训练后，重新加载增量到完整模型逐条验证。pt 为本项目的 A/B 矩阵，非 PEFT 或 GGUF 文件。

## 复现
在项目根目录 portable 下使用 Python 3.13、CUDA 版 PyTorch 2.14.1、transformers 5.4.0、tokenizers 0.22.2、huggingface_hub 1.7.1、safetensors 0.8.0、numpy、mujoco 4.2.0、scipy、opencv-python。设置 PYTHONPATH 含 portable，使用 python -X utf8 运行。Qwen/Qwen3.5-2B 官方单分片权重存为 sft/Qwen2B/model.safetensors，SHA-256 aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1，同目录需要 config.json、tokenizer.json。可用 fetch.py 下载到空目录。本机实际由 Hugging Face 下载并通过 ModelScope 续传，最终校验通过。压缩包不含大模型、第三方依赖或机器人资产。

1. sft/data.py 根据历史日志与固定模板生成数据。历史评估31+15条，另外20条压力测试，200条合成监督样本源自50条表达×4种前缀，15条独立纠错池。按完整字符串排重，模板与任务语义存在相似性。
2. python -X utf8 -c "import sys;sys.path.insert(0,'sft');import latency,distill" 运行训练、延迟测量和蒸馏。learn.py 单独运行会重训和覆盖 pt。纠错阶段重复10次混入纠错池4个失败样本，未使用历史测试集。蒸馏单独从基座开始，使用历史9B的46个硬标签，包含教师错误，评估仅使用额外20条。
3. sft/sim.py 从原仿真36个场景产生搬运结果，sft/check.py 生成意图并按场景配对，sft/summary.py 汇总。使用随包保存的仿真结果时可跳过 sim.py。执行估算只对判搬的样本采用物理试验结果，未模拟错误意图的实际后果。候选采用原分层排序。check.py 中 gate 为事后否定词拦截实验，未作为模型成绩或执行保护。
4. python -X utf8 sft/predict.py "拿起红色物品向上十厘米再向右十厘米" 仅打印预测，不下发动作。

以逐条输出 plain_audit、strict_live、sft_live、rsi_live、distill_audit 为准。train.log 内的批处理原始分数有一个基线样本和逐条结果不同。时间为热机文本输入到一个受限意图返回，含分词与同步，不含视觉、调度、模型加载或动作执行。
