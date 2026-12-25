# EdgeHarness 随机闭环实验

在 Orin 的 EdgeHarness-NDcwgT/v2.2-pool/mini/general 运行。使用 v23 仿真依赖和独立的应用层 Harness 原型。没有替换主调度器，也未连接实体机械臂。

## 复核

直接打开 QwenGeneral.html。也可以在本目录用 Python 3.10+ 依次执行 python -X utf8 report.py 和 python -X utf8 monitor.py。runs.csv 是每局结果，decisions.csv 是逐步记录，paired.csv 为固定画面交叉回放，alerts.csv 是离线告警。case 为基线，opt 为优化。两者都有 Harness。本次不测有无 Harness 的差异。

## 闭环

batch.py 用种子 4261 从四列三色一空的排列中抽八个不同布局，随机选物与目标。偶数编号堆叠，奇数移到空位。6、7 号仅在首次发出抓取时模拟一次未响应。两组复用 cases.json。不同策略可能走到不同画面。每局一次规划，最多五次判决，连续三次相同操作及结果或故障提前停止。

初始 RGB 固定区域颜色识别 → 列表 → 千问规划 → 当前 RGB、夹爪接触、按成功动作更新的列表和历史 → 千问输出持物、是否达标和下一步 → 通用 pick_N 或 put_N → MuJoCo 执行并重新取图。底层高度依赖仿真，不是纯视觉控制。没有提供正确动作序列。truth 文件只供离线评分。草案允许省略 done，下一步按当前状态的直接路径打分，其他可行绕路可能被扣分。放稳要求布局正确、松手、撤高、漂移小于 1 mm。完整结束还须模型主动 done。检查器只使用判决前遥测，和评分共享仿真接触来源，不代表独立视觉识别能力。

## 性能对照

fast.py 在判决时以 448×302 JPEG 和 GBNF 短格式替代 800×540 JSON 请求，保留三个逻辑字段。优化闭环还重复当前夹爪遥测，按开合屏蔽不可执行的抓取或放置。规划保持原样。replay.py 对四个固定阶段各轮换四种配置，不加开合过滤或重复遥测。编号 0 原图 JSON，1 缩图 JSON，2 原图短格式，3 缩图短格式。短格式含对应格式说明。ms 是客户端测量，含图像准备与 HTTP，input_ms 与 decode_ms 来自服务端，不能直接相加代替总时延。基线闭环有两次探测请求重叠，比较速度请用固定回放。缓存、顺序和样本量均限制外推。

## 在原工程复跑

使用独立工程副本，在空的 mini/general 目录仅放包内 Python 文件和 start.sh。依赖原工程 v23/env.sh、MuJoCo、Pillow、llama.cpp、Qwen3.5-9B Q4_K_M 与 /dev/shm/ehmini/mm.gguf。确认端口空闲且无服务使用同一密钥文件。从 v2.2-pool 启动 bash mini/general/start.sh，待模型就绪，在另一终端依次执行以下命令。请勿覆盖已有结果。

    bash v23/env.sh mini/general/batch.py
    bash v23/env.sh mini/general/runopt.py
    bash v23/env.sh mini/general/replay.py
    cd mini/general
    python3 report.py
    python3 monitor.py
