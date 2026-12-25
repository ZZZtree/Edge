# Marvin–DexHand Control SDK

版本 `0.6.0`，交付日期 2026-12-25。面向 NVIDIA Jetson / Marvin 双臂控制器 + 左手 DexHand 的**实机控制 SDK、调试手册和 AI 对齐包**。**所有会驱动手指的高层运动 API 现在默认并行/同步节拍。**

> 其他 AI 模型先读 [AGENTS.md](AGENTS.md)，再读 [硬件映射](docs/hardware_mapping.md) 与 [安全/恢复](docs/safety_and_recovery.md)。本包包含真实的实机运动配方；只读验证与实机运动必须明确区分。

## 1. 交付内容

```text
marvin-dexhand-sdk/
├── AGENTS.md                       AI 操作契约（最高优先级）
├── README.md
├── VERSION
├── include/marvin_hand/
│   ├── protocol.hpp                无厂商依赖的纯协议编解码层
│   └── sdk.hpp                     RobotSession / SafetyPolicy / MotionReport API
├── src/sdk.cpp                     厂商 SDK 封装、恢复流程、拇指协同抓握
├── apps/marvinctl.cpp              统一 CLI
├── tests/protocol_tests.cpp        离线协议黄金向量/故障帧测试
├── scripts/build.sh                远端构建脚本
├── docs/
│   ├── hardware_mapping.md         板号、关节、范围、方向
│   ├── protocol_reference.md       帧格式、模式、错误码
│   ├── safety_and_recovery.md      安全状态机、清错/恢复/回零
│   ├── debug_postmortem.md         本次踩坑、根因、修复与证据
│   ├── testing_evidence.md         实机证据与可复现测量
│   ├── api_reference.md            API 契约、返回语义、退出码
│   └── ai_alignment.md             给其他模型的提示模板/评估清单
├── reference/verified-cli/         本次实际验证的独立 C++ 配方（用于追溯）
└── evidence/logs/                  关键原始日志摘录
```

## 2. 已实机验证的能力

- 只读查看双臂控制器状态、7+7 伺服错误、关节角、温度、PDO。
- 使能左手 CAN/485 遥测并按板解码位置、电流、错误。**纯只读观察不发送运动目标。**
- 控制器级 `ClearErr()` + `Disable('A'/'B')` 复位到 state 0；随后 `SetJointMode` 低速度/低加速度使能到 state 1。
- 单板 `CLEAR_ERROR (03 A4)`，并在干净正常反馈连续约 500 ms 后判定恢复。已在真实锁存 `board1 err=4` 上验证。
- 左手机械向张开方向的分步回零配方（已验证张开食指/中指/无名指等；拇指/小指个别轴响应较慢）。
- `reset-hand-zero`：SDK 高层 `resetHandJointsZero`，按官方 `reset_joints()` 语义把全部六板十二电机目标设为0°（`CASCADED_PID 0x44`）。**v0.6.0默认五指同步下降**：每tick所有活动轴按同一归一化进度从实测起点向0下降，逐轴/逐板限流和恢复保留。旧逐板自适应实现更名为`resetHandJointsZeroSequential`仅诊断；v0.6.0尚未实机执行同步复位，历史实机数据是旧顺序算法。
- 非拇指手指的低电流分步屈曲及有限故障恢复配方（已在食指、中指、无名指、小指上实机试验）。
- **官方推荐 `IMPEDANCE_GRASP (0x77)` 拇指协同抓握**：v0.6起默认`graspThumb`三轴同一节拍并行从实测起点推进（`th_rot`、`th_mcp`、`th_dip`）；旧“先转完再屈曲”实现更名`graspThumbSequential`仅诊断。历史v0.1–0.4顺序拇指实机约30°成功的证据保留，但不代表0.6同步版已验证。
- `makeFist` / `marvinctl fist` **v0.5.0默认软件同步**：官方握拳目标（四指双轴90°、拇指旋转120°、MCP/DIP30°）；每个节拍(tick)向所有活动板发同一进度比例的目标，五指并发收紧，板间发送间隔仅帧入队耗时；逐轴保护、故障隔离保留。`makeFistSequential`仅保留给诊断，不再默认。v0.5.0是代码更新，**尚未在实机执行新的同步握拳验证**；v0.4.0实机数据来自旧顺序模式，仅作安全/平台期参考。
- 结构化轨迹/报告：每步目标、实测、峰值电流、故障帧、恢复次数、最终位置。

没有在本包中验证/声明的范围：右手、双臂任意轨迹规划、力控、拖动、PVT、固件升级、控制器内部固件、碰撞检测认证、医疗器械级安全。不要从“能发一条命令”推断这些未测试能力。

## 3. 远端构建

依赖：Linux `aarch64`、g++ C++17、厂商 Marvin 控制 SDK 源码目录（包含 `MarvinSDK.h/.cpp`、`Robot.cpp` 等）。当前机器人上源码在：

```text
/home/rock/marvin-check.GorKED5n/sdk/contrlSDK100343
```

该目录是历史工作副本，**未随本交付包再分发厂商代码**。`build.sh` 默认使用上述路径，可用 `MARVIN_SDK_ROOT=/path/to/contrlSDK100343` 覆盖。

本 SDK 已部署并编译在 `/home/rock/marvin-dexhand-sdk`：

```bash
cd /home/rock/marvin-dexhand-sdk
bash scripts/build.sh
./build/protocol_tests
./build/marvinctl version
```

构建要点：仓库检出的预编译 `libMarvinSDK.so` 实测与当前 ARM64 主机 ABI 不符（linker: wrong format）。`build.sh` 因此用同一厂商源码重新编译到 `build/libMarvinSDK.so`，并设置 RPATH。不要用 `-m32`/x86 产物。

## 4. CLI 快速参考

```bash
# 只读、随时可做
./build/marvinctl status
./build/marvinctl observe --seconds 2

# 状态改变（先确认人类授权）
./build/marvinctl clear-errors                 # 仅清有锁存错误的板
./build/marvinctl clear-errors --board 1
./build/marvinctl reset-controller             # ClearErr + Disable A/B -> state 0
./build/marvinctl enable-arms --vel 10 --acc 10 # SetJointMode -> state 1

# 拇指抓握（会真实运动，默认只到30°；先读 AGENTS.md）
./build/marvinctl thumb --rot 30 --flex 30 --step 3 --speed 3000 --current 20

# 全手12电机复位到0°（大行程，必须显式授权；默认1°/步、速度3000、20 mA）
./build/marvinctl reset-hand-zero   # v0.6默认五指同步下降；默认3°/拍、350ms节拍、20mA、逐轴安全保护

# 左手全手成拳（大行程，必须显式授权；默认官方握拳目标，测试后保持不自动松开）
./build/marvinctl fist   # v0.5默认同步节拍；不是严格硬件广播，未在实机重新测试
```

`thumb` 的 `--rot` 对应 `th_rot` 目标角，`--flex` 对应 `th_mcp/th_dip` 目标角；位置结果仍以原始 `0.01°` 计数打印。`reset-hand-zero` 一次调用自动进行最多 `--rounds`（默认12）轮；每轮逐板从最新实测继续，某轴单轮超时不清除历史，只在该轴**连续** `--stall-rounds`（默认2）轮下降不足40计数（且未进容差）后停轴；全部达标或无轴可继续则提前结束。trace含每步与 `ROUND_SUMMARY`。只有全部板两轴都进入 `arrivalTolerance=80` 计数才返回0。退出码：`0` 达标；`5` 自动多轮后仍有量化残差/未完全达标但无中止故障；`6` 安全中止；`2/3/4` 参数/连接/操作错误。

## 5. C++ API 最小示例

```cpp
#include "marvin_hand/sdk.hpp"
#include <cstdio>
using namespace marvin_hand;

std::string err;
auto robot = RobotSession::open(err);
if (!robot) return 1;

RobotSnapshot snap{};
ServoErrors servo{};
robot->snapshot(snap);
robot->servoErrors(servo);
if (!snap.arms[0].positionReady() || !snap.arms[1].positionReady() || !servo.clean())
    return 2; // 不满足运动前提，先按 docs/safety_and_recovery.md 处理

SafetyPolicy policy;                  // 默认20mA/3000speed/3°步长/90,140mA限流
MotionReport r = robot->graspThumb(3000, 3000, policy); // 30°,30°
std::printf("%s\nfinal th_dip=%d th_mcp=%d\n", r.detail.c_str(), r.lastPos1, r.lastPos2);
```

底层通用命令也开放：

```cpp
HandCommand c;
c.board = 2;
c.mode = ControlMode::ImpedanceGrasp;
c.enableMask = 0x01;   // 只使能该板 motor1(th_rot)，不碰 motor2(ff_spr)
c.pos1 = 3000;         // 30.00°
c.speed1 = c.speed2 = 3000;
c.current1 = c.current2 = 20;
robot->send(c);
```

自定义轴控制必须自己实现闭环到位、限流、故障恢复；高层 `graspThumb` 已包含这些保护。`RobotSession` 非线程安全、全局厂商 SDK 单实例；析构自动 `OnRelease()`。不要让 Marvin App/另一进程同时持有控制器。

## 6. 一次拇指抓握的内部顺序

1. 打开左手板1、2周期反馈（30 ms）。
2. 采集基线并确认双臂 position-ready、无硬限流。
3. 若已有锁存 motor error，先 `CLEAR_ERROR` 并等待持续健康反馈。
4. **Phase th_rot**：只给板2 motor1 发送 `0x77`，从实测 `th_rot` 每步 +3°向目标推进；不使能 motor2。
5. **Phase th_mcp/th_dip**：板1 enable=3；`th_mcp` 为主动到位轴每步 +3°；`th_dip` 目标不低于其起始屈曲位，超过后与 `th_mcp` 同角递增。`th_dip` 可以比指令滞后，不能因它略滞后而阻断 `th_mcp`。
6. 故障帧/正常反馈错误位 → 仅隔离该板 → 清错 → 恢复确认 → 从实测位置继续，每板最多2次。
7. 1.5 s 保持检查，关闭反馈遥测；电机保持最后目标，不自动松开。

## 7. 已知限制与交付状态

- **当前机器人状态是易变的**：最后只读验收（2026-12-25 12:53 CST 左右）显示左手停在闭合/屈曲姿态，三指和拇指姿态见 [testing_evidence.md](docs/testing_evidence.md)。使用 SDK 前重新 `status`/`observe`，不要相信文档里的历史读数就是此刻状态。
- SDK `marvinctl thumb --rot 30 --flex 30` 的相同协议/映射/增益已在实机把三轴推进到约30°。为避免未经授权再次运动，最终 SDK 版本只重新执行了离线测试和只读实机验收；没有在交付阶段再次发送运动。原始最终配方 `thumb_grasp_run3.log` 与早期完整独立程序在证据/参考目录中留档。
- 自动恢复分支已集成并在真实锁存错误上验证清错；最后一轮正常拇指续行没有产生新故障帧，因此那次运行没有触发自动恢复，不能声称“自动恢复在故障中已端到端验证”。独立 `hand_clear_test` 和 `thumb_grasp_run3` 合起来验证了“真实锁存错误可清除”“清除后可继续运动”。见证据说明。
- 非拇指多指连续握拳的完整自动恢复控制器仍是参考配方（硬编码阶段目标），尚未全部收编为高层 API；其安全设计、日志和源码供对齐。
- 厂商库不是本包版权物；对外再分发前请确认厂商许可。`docs/` 和 `include/`/`src/` 为本项目整理的原创封装和文字。
