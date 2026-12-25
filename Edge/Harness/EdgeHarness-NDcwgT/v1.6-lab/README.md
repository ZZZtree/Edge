# EdgeHarness 预测实验台 1.6

在 Jetson AGX Orin 的 Ubuntu 桌面打开 **EdgeHarness 预测实验台 1.6**，或从 `~/EdgeHarness-NDcwgT/v1.6-lab` 运行 `bash start.sh`。旧版入口保留。所有操作限于 MuJoCo 仿真。

## 先做一组受控实验

1. 在“自由操作”保留默认布局 0、8 条候选、提升 102 mm，勾选视觉联锁。点击“预设 A/B”。系统重置两次，运行相同计划。先叠放红块和绿块，再侧向夹住底层绿块，将两块一起送到左托盘。
2. 点击顶部“实验记录”。在下拉列表中选择对应实验。橙线表示 A 直接推理，蓝线表示 B Harness。图中 33 ms 虚线是视觉周期，曲线为每帧从计划启动到结果返回的时长。向下滚动表格查看资源、首 token 与物理验收数据。
3. 勾选“B 先运行”复测。切到“力控旋盖”，默认 10 N，按相同方法运行。机械手旋开瓶盖，夹具抬瓶后移，手把盖子垫在原位。瓶身降下后夹具松开，检查瓶底是否由盖子独立支撑。
4. 关闭视觉联锁，重复同一组实验，分离视觉延迟对任务耗时的影响。保留原始 CSV，每种配置多次交叉重复，分别看成功率和成功任务耗时。请勿把提前报错退出当成提速。

## 尝试自己的任务

- “发送并执行”支持打字及离线语音转文字，沿用当前状态。“模型输出”可查看 Qwen 返回的 JSON、控制器补全的前提步骤以及预测记录。普通操作没有持续并发压测。
- “指令 A/B”从所选布局的初始状态生成一次模型计划，再复用计划做两次物理执行。请给出完整任务，指令中避免仅用“它”引用当前手持物。模型规划时间、后台预热、每轮结束后的推理收尾均不计入 A/B 任务执行时间。自定义任务的通过判据是计划完整执行且未触发技能检查失败。仍需核对模型是否理解了用户意图。
- “自由操作”可试“把红色方块放在绿色块上，再从侧面夹起绿色块”。持物后可继续说“把它放到左托盘”。“换布局”在六组固定种子的初始位置间切换，当前布局在两轮之间保持不变。可调整候选数和侧夹提升高度。也可试旋转、改变夹持力和相对参照物放置。
- “力控旋盖”可试“抬起瓶身，把瓶盖垫在瓶底，再放下瓶身”，也能分别夹紧、开盖、放托盘。夹持目标可在 5 到 16 N 之间设定。放下盖子后需重置再开始新的开盖任务。
- “桌面清理”和“双手协作”保留抽屉、11 件收纳、双手跨障碍搬运等原有任务，主要用于并发对照。当前短时物理预测仅用于侧夹提升、侧夹搬运、垫盖对位这三个阶段。

## 预测和控制

brain.py 以本机 Qwen 3.5 9B Q4_K_M 选择高层动作和目标，control.py 检查前提。MuJoCo 的位置、速度与接触构成可复制的世界状态，未从实拍画面重建场景。side.py 选择有几何余量的水平进入方向，手掌保持朝下，手指从侧面进入并夹住底层方块。当前支持桌面方块和最多两层堆叠，有净空、稳定、接触及抓取范围限制。

predict.py 在当前支撑状态上复制仿真，4 个 CPU 工作线程并行评估 4 至 12 条速度、手指闭合量不同的候选控制序列。每条向前模拟 120 步，共 240 ms。筛除持物跟踪误差过大或上下层相对漂移过大的方案后，按轨迹偏差、落点误差和控制改变量评分。执行得分最好的前 60 步，再读回仿真状态重算，到达目标时提前结束。关节偏置补偿使用当前值外推，预测与执行可能有差异。计算期间主窗口同步等待，2 ms 是仿真步长，未保证 500 Hz 墙钟实时控制。

握持时力反馈与手指控制见 force.py。lid.py 的独立瓶盖采用等效螺纹阻力，瓶身为自由刚体，由带水平与垂直滑轨的两侧夹爪抬起。模拟松夹后的连续 1 秒内按 20 ms 间隔检查瓶盖接触、瓶体直立、偏移、瓶底高度及夹爪离开。机器人和物体是自建的简化仿真模型。没有接入真实机械臂、学习型 VLA 或任意工具操作，也未实现全局任意六维位姿避障。

## Harness 和采样口径

- A 直接执行各模型，CPU 将图像排成浮点通道，显式拷贝输入和完整检测张量，语言模型整段预填充。B 通过 Harness 调度，使用 32 token 分块预填充、前台让行、映射内存、CUDA Graph 和 GPU Top-1 归约。对照包含合并优化，无法将收益单独归因于调度器。两组使用相同规划器、仿真步长和每轮候选预算，实际选中的控制量可因状态反馈而不同。
- YOLOX-S 按 33 ms 周期处理最新渲染帧，Vosk 每 4 秒处理相同离线样本，后台 Qwen 按 5.5 秒周期处理监视请求。模型可能错过周期或重复消费同一画面。检测类别进入监视请求，抓取坐标来自场景状态。视觉联锁在最新已完成视觉结果对应的画面年龄超过 160 ms 时保持关节目标，物理继续推进。等待量以仿真步长累计。
- runs 下每次实验一个目录。summary.json 列出两轮结果，b 表示 A，h 表示 B。events.csv 记录计划和返回时刻，render.csv 记录画面更新、物理状态、画面年龄和等待，sensors.csv 为 tegrastats 采样，predictions.json 记录每轮预测。新增任务会写 task.json。CPU 核数为 Qt 进程和压测子进程的平均占用，GPU 和 RAM 为整机，RAM 包含其他进程且与 GPU 共享。EMC 缺测保留空值。画面更新间隔不能等同于硬件控制周期。
- 主窗口和原有模型服务会占用资源。需要可重复结果时固定功耗模式、其他后台进程、布局、候选数、输入样本和运行顺序，避免测试时转动视角或操作仿真。

## 环境与代码

已安装设备复用 v1.4-lab 的 deps、frame.bin、vision.plan、vosk、vosk-model-small-cn-0.22，依赖早期工程目录。源码包不含权重、TensorRT 引擎、编译产物和 Python 依赖。在原工程中新建同级目录时执行以下命令。已有依赖链接时请跳过建链。

```bash
for f in deps frame.bin vision.plan vosk vosk-model-small-cn-0.22; do
  ln -s "../v1.4-lab/$f" "$f"
done
bash load/build.sh
bash install.sh
bash start.sh
```

在 Ubuntu 图形会话内使用相同环境复测。experiment.py 默认在两个场景分别运行正反顺序，输出截图和日志。demo.py 测试自然语言指令。sweep.py 在桌面或 Orin 使用相同 MuJoCo 版本执行无渲染参数测试。

```bash
export PYTHONPATH="$PWD/deps"
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:$LD_LIBRARY_PATH"
python3 experiment.py
python3 experiment.py --once --custom --no-gate
python3 demo.py
python3 sweep.py
```

使用开源项目 [MuJoCo](https://github.com/google-deepmind/mujoco)、[llama.cpp](https://github.com/ggml-org/llama.cpp)、[Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)、[YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) 和 [Vosk](https://github.com/alphacep/vosk-api)。本地实测采用 MuJoCo 3.3.7、PyQt5、CUDA 和 TensorRT。推理依赖设备上的 ~/llama.cpp 与 ~/models/qwen3.5-9b-q4_k_m.gguf。
