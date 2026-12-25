# Changelog

## 0.6.0 — 2026-12-25

- **所有手指运动默认并行**：新增`src/reset_sync.cpp`，`resetHandJointsZero`/`marvinctl reset-hand-zero`默认所有活动轴同一进度同步下降，从实测起点插值到0；旧自适应多轮改名`resetHandJointsZeroSequential`仅诊断。
- 新增`src/thumb_sync.cpp`，`graspThumb`/`marvinctl thumb`默认`th_rot`+`th_mcp`+`th_dip`同一节拍并行推进；旧先旋转后屈曲改名`graspThumbSequential`仅诊断。
- `makeFist`/`fist`保持同步并改为从实测起点插值，适用于非零起始姿态。
- 同步复位默认每拍3°上限（300计数）、350ms节拍、20mA、软/硬90/140mA、故障有限恢复；返回`ticksPlanned/ticksCompleted`，不再用多轮逐板超时。
- 仅完成远端编译及离线协议测试；本次按要求不发送新的实机运动，v0.6同步复位与同步拇指尚未实机验证。

## 0.5.0 — 2026-12-25

- 默认 `makeFist` / `marvinctl fist` 改为**五指软件同步节拍控制**：同一归一化进度、每tick向全部活动板发目标，五指同时运动；新增 `src/fist_sync.cpp`、`syncTickMs=350`、`FistReport::ticksPlanned/ticksCompleted`。
- 旧逐板算法重命名为 `makeFistSequential`，只作诊断参考；不再由CLI默认调用。
- 板2仍只驱动`th_rot`，不使能`ff_spr`；逐板故障恢复、软/硬限流、终态保持保留；硬件广播0x100未验证未启用。
- 后续获授权实机运行一次同步握拳：30/30节拍完成，五指按相同progress同步上升；拇指到2945,2945(30°)，四指同步到7472(约74.72°)平台；板2旋转约7500时motor1故障锁定并park。v0.4顺序版实测数据仍单列，不与同步结果混淆。
- 同步轨迹改为从各轴实测起点插值到目标，绝不假定起始为0，也不会把已在目标以上的预置轴先反向驱动。

## 0.4.0 — 2026-12-25

- 新增 `RobotSession::makeFist(FistTargets,SafetyPolicy)` / `marvinctl fist`：合规的左手全手成拳 API，使用官方推荐 `IMPEDANCE_GRASP (0x77)`，单次调用自动多轮收敛。
- 默认目标取自官方 `TestSequence.FIST`：四指 MCP/DIP 90°，拇指旋转120°、MCP/DIP 30°；CLI可覆盖但校验官方范围。
- 板2只使能 motor1(`th_rot`)，不驱动 motor2(`ff_spr`)；其余板双电机。逐轴进度、连续无进展停轴、故障有限清错恢复、软/硬限流与最终统一汇总均纳入 `FistReport`。
- 成拳结束电机保持最后目标，不自动松开；需授权后另行复位。
- 实机结果：官方目标下拇指双轴到2945,2945达到30°容差；食指/中指/小指双轴稳定在7472计数平台（约74.72°，未到90°）；拇指旋转约106°未到120°；无名指上升到约4690/4200后motor2报故障并park。`exit=5, all_reached=0, fault_frames=1`，详情见testing_evidence。

## 0.3.0 — 2026-12-25

- `resetHandJointsZero`/`marvinctl reset-hand-zero` 改为**单次调用内部自动多轮收敛**：每轮从最新实测继续；单轮超时只结束该轮，不再直接结束整个调用。
- 每轴独立记录连续无进展轮数（默认 `resetNoProgressRounds=2`），有进展则清零；默认最多 `resetMaxRounds=12`，最小有效进展 `resetProgressCounts=40` 计数。手臂/硬限流/链路异常仍全局停止，软电流停该板。
- 增加 `HandResetReport::roundsUsed`、CLI `--rounds`/`--stall-rounds` 和每轮 `ROUND_SUMMARY` trace。
- 默认复位参数统一为速度3000、20 mA、1°步长、6000 ms settle；真机实测残余量化零点仍如实返回5而不是伪报全零。
- 修复汇总标志：全部轮结束后按最终实测重算每板 `reached`，包括此前已经达标而未参与后续驱动的板。

## 0.2.0 — 2026-12-25

- 新增 `RobotSession::resetHandJointsZero` / `marvinctl reset-hand-zero`：全部六板十二电机受保护地目标0°，官方 `CASCADED_PID 0x44` 语义，逐板分步、软/硬限流、每板有界清错恢复。
- 实机多轮收敛测试后更新默认速度：250→3000（仍20 mA）；250时拇指完全不响应，3000时能够降到量化残差。
- 新增0°目标黄金向量测试、完整分步trace、`HandResetReport` 和实机结果证据。

## 0.1.0 — 2026-12-25

- 首个交付版：把本次从零定位、调试和实机验证的左手控制经验固化为 C++17 SDK、CLI、协议测试、安全/复盘/对齐文档。
- 增加 `RobotSession`、`SafetyPolicy`、`MotionReport`、`HandCommand/HandFrame` 与 `marvinctl`。
- 固化官方 DexRobot/pyzlg_dexhand 板号/关节映射与 `IMPEDANCE_GRASP (0x77)` 协同拇指抓握配方。
- 固化故障帧/正常反馈错误解析、`CLEAR_ERROR (03 A4)`、恢复验证、有限重试与硬限流。
- 归档实机验证过的独立 C++ 配方和代表性原始日志。
- 远端用厂商源码编译、通过离线协议测试，并用新SDK只读查询完成实机验收。
