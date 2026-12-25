# AI 端侧部署学习路线

用 8 周完成一个离线图片分类器。给它一张本地图片，它能在目标设备上显示最可能的 5 个类别和处理耗时。最后用实测数据解释为什么选择当前模型、运行方式和精度。

按每周 6～8 小时安排，默认会写基础 Python，有一台普通电脑。先用 CPU 完成前 3 周。已有训练经验可以直接做第 1 周的验收，再从第 2 周开始。初学 Python 可以先用 1～2 周补函数、数组、文件读写和 [PyTorch 张量与模型基础](https://docs.pytorch.org/tutorials/beginner/basics/intro.html)。

## 第一阶段  把结果做对

### 第 1 周  建立可信的参考结果

- [ ] 用预训练的 [MobileNetV3-Small](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v3_small.html) 做推理。弄清权重、标签表、图像预处理之间的对应关系。
- [ ] 准备 10 张不同的图片。保存文件名、预处理后的输入张量、模型原始输出和前 5 个类别。后续每次迁移都用这批样本排查问题。
- [ ] 做一次故障实验。把 RGB 的红蓝通道对调，观察原始输出和类别排名如何变化，再恢复正确顺序。

**第一课可以直接做这个练习。** 在已经安装 torch、torchvision 和 Pillow 的 Python 环境中，准备一张名为 sample.jpg 的图片。首次加载预训练权重需要联网下载，后续可以使用本地缓存。

```python
import torch
from PIL import Image
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

weights = MobileNet_V3_Small_Weights.DEFAULT
model = mobilenet_v3_small(weights=weights).eval()
with Image.open("sample.jpg") as image:
    x = weights.transforms()(image.convert("RGB")).unsqueeze(0)

with torch.inference_mode():
    logits = model(x)
    scores, indices = logits[0].softmax(dim=0).topk(5)

print(x.shape, x.dtype, logits.shape)
for score, index in zip(scores.tolist(), indices.tolist()):
    print(f"{weights.meta['categories'][index]}  {score:.2%}")
torch.save({"input": x, "logits": logits}, "reference.pt")
```

**验收**　能解释输入 `[1, 3, 224, 224]` 的四个维度，知道输出中的类别编号如何变成文字，能区分原始分数和经过 softmax 的概率。

### 第 2 周  导出模型，验证转换结果

- [ ] 跟着 [PyTorch 导出 ONNX 教程](https://docs.pytorch.org/tutorials/beginner/onnx/export_simple_model_to_onnx_tutorial.html) 操作。先固定输入尺寸和批量大小，了解计算图、算子和算子集版本。
- [ ] 用 ONNX Runtime 在 CPU 上运行导出的模型。先给两个推理程序喂同一份保存好的输入张量，比较原始输出的最大绝对误差和第一名类别。
- [ ] 再让两个程序分别读取原图，独立完成预处理。如果第一轮一致、第二轮不一致，逐项排查颜色顺序、缩放、裁剪、归一化和维度顺序。

**验收**　交付一份逐图对照表。对排名变化的样本，检查前两名分差和数值误差，能说明差异出现在哪一步。

### 第 3 周  建立性能基线

- [ ] 分开计时模型加载、首次推理、图片解码与预处理、模型推理、后处理和完整请求。完整请求从收到图片到给出结果，单独计时。
- [ ] 练习时可以先预热 20 次，再测 200 次。固定设备、电源模式、线程数、输入和批量大小，记录中位数 P50 和第 95 百分位 P95。若改用异步加速器，计时结束前要等结果就绪。
- [ ] 用 [ONNX Runtime 性能分析工具](https://onnxruntime.ai/docs/performance/tune-performance/profiling-tools.html) 查找耗时算子。正式测速时关闭详细追踪。

**验收**　能回答“如果模型推理时间减半，用户能快多少”。例如串行处理一张图需要 50 毫秒，其中推理占 20 毫秒，其他环节不变时总耗时会降到 40 毫秒。

## 第二阶段  让程序在目标设备上运行

### 第 4 周  只选一条平台路线

| 手头的设备或目标 | 本周学习重点 | 第一个成果 |
|---|---|---|
| Windows 或 Linux 电脑 | [ONNX Runtime C++](https://onnxruntime.ai/docs/get-started/with-cpp.html)、CMake、图像读取、缓冲区生命周期 | 命令行传入图片路径，输出前 5 名 |
| Android 手机 | [ONNX Runtime 移动端示例](https://onnxruntime.ai/docs/tutorials/mobile/)、Kotlin、应用资源与后台推理 | 关闭网络后在相册选图分类 |
| iPhone | Swift、Core ML 或 ONNX Runtime、图片方向和尺寸处理 | 真机离线选图分类 |
| Linux 开发板 | ARM 环境、动态库、设备端调试，先用 CPU 建立基线 | 在板上复现电脑的分类结果 |

没有其他设备时就选电脑路线。若目标是专用 NPU，尽早查清目标芯片支持的模型格式、算子和量化方式，再安排转换实验。

### 第 5 周  集成真实输入

- [ ] 把程序拆成初始化、预处理、推理、后处理和资源释放。连续处理多张图片时复用已加载的模型。
- [ ] 在目标设备上复测第 1 周的样本。分别试一张横图、一张竖图、一张大图和一个损坏的文件。
- [ ] 加入相册、目录批处理或摄像头输入。使用摄像头时，记录从取帧到显示结果的延迟，观察是否出现旧帧排队。

**验收**　断网、重启程序后仍能运行。输入异常时给出明确提示，后续正常图片仍能处理。

## 第三阶段  用实验决定是否优化

### 第 6 周  量化与精度评估

- [ ] 保留原始 FP32 模型。阅读 [ONNX Runtime 量化指南](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html)，尝试训练后 INT8 静态量化，用接近使用场景的数据校准。目标后端支持时也可比较 FP16。
- [ ] 准备一份与校准集分开的带标签测试集，类别要与模型标签对应。用同一批样本比较准确率、体积、峰值内存和延迟。
- [ ] 如果没有真实标签，只报告与 FP32 模型的预测一致率。第 1 周的 10 张图片适合排查流程问题，无法据此推断整体准确率。

**验收**　写明精度允许下降多少、设备需要多快，再根据实测结果选版本。量化后模型文件变小，真机延迟仍可能上升。

### 第 7 周  定位并消除一个瓶颈

- [ ] 若预处理慢，检查重复缩放、格式转换和内存复制。若推理慢，先比较线程数，再尝试可用的 GPU 或 NPU 后端。
- [ ] 使用加速后端时，检查哪些算子实际运行在加速器上，哪些回到 CPU，以及设备间数据复制的开销。
- [ ] 每次只改变一个变量。连续运行 10～15 分钟，对比开始和结束时的延迟、内存与温度，记录设备能提供的指标。

**验收**　提交一组可复现的对照实验。即使优化未带来收益，也要能解释原因并保留原方案。

### 第 8 周  做成可复现的项目

- [ ] 整理运行说明、依赖版本、模型来源、转换脚本、样本、验证程序和性能报告。
- [ ] 从一次干净启动开始，完成模型加载、离线推理、异常输入处理和连续运行演示。
- [ ] 用下面的表格写一页选型结论。记录设备型号、系统、运行库版本、线程数、输入尺寸、样本数和测试条件。

| 版本与后端 | 准确率或一致率（注明口径） | 文件 MB | 峰值内存 MB | 冷启动 ms | 推理 P50 ms | 端到端 P50 / P95 ms |
|---|---|---|---|---|---|---|
| FP32 CPU 基线 | | | | | | |
| 量化版本 | | | | | | |
| 优化版本 | | | | | | |

## 下一步按目标选一个项目

- **实时视觉**　从分类转向目标检测，学习框坐标还原、非极大值抑制和相机流水线。用端到端延迟、漏检和误检评估。
- **人体动作识别**　先用录好的关键点序列验证模型，再接实时姿态估计。重点检查关节顺序、坐标归一化、时间窗口、缺失帧和动作触发延迟。
- **端侧大语言模型**　如果这是主要目标，可以在第 3 周后直接换项目。用小型语言模型做离线问答，研究分词、权重量化、KV 缓存、上下文长度，分别测首字延迟、生成速度和内存峰值。
- **单片机与 TinyML**　如果明确要做微控制器，可直接从小型传感器分类或关键词识别入手。先确定 Flash、RAM 和功耗预算，再学习定点量化、算子支持和静态内存分配。
